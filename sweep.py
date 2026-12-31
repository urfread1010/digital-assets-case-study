#!/usr/bin/env python3
"""数字资产减法工具：按使用频率排序 -> 形态分档 -> 分批送回收站。

不建数据库、不做索引服务、不自动替你判断价值。只做三件可复算的事：
  rank     读 ActivityWatch SQLite，给出该先盘哪一块
  classify 读一个目录，给出形态分布（空壳 / 运行缓存 / 多媒体 / 文档 / 其他）
  trash    把明确判死的东西分批送系统回收站（默认 dry-run）
"""
import argparse, collections, datetime, json, os, sqlite3, sys, time

CACHE_DIRS = {'node_modules', '.minecraft', 'runtimes', 'PCL', 'vendor',
              '__pycache__', '.pnpm-store', 'dist', 'build', '.cache',
              '.venv', 'venv', 'site-packages'}
MEDIA_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp4', '.mov',
             '.mkv', '.avi', '.m4a', '.mp3', '.wav', '.pdf'}
DOC_EXT = {'.md', '.txt', '.json', '.csv', '.xlsx', '.xls', '.docx',
           '.pptx', '.py', '.java', '.html', '.css', '.js', '.toml'}
MB = 1048576


def human(n):
    return f'{n/MB:.2f}MB' if n >= 1024 else f'{n/1024:.1f}KB'


def cmd_rank(args):
    """从 AW 事件里按标题聚合使用时长，回答『先盘哪块』。"""
    db = args.aw
    if not os.path.isfile(db):
        sys.exit(f'AW 数据库不存在: {db}')
    con = sqlite3.connect('file:' + db.replace('\\', '/') + '?mode=ro', uri=True)
    ids = [r[0] for r in con.execute('select key from bucketmodel where id like "%window%"')]
    if not ids:
        sys.exit('AW 中没有 window bucket')
    q = f'select timestamp,duration,datastr from eventmodel where bucket_id in ({",".join("?"*len(ids))})'
    now = time.time()
    cuts = {'近7天': now - 7*86400, '近30天': now - 30*86400}
    agg = {k: collections.Counter() for k in cuts}
    total = 0
    for ts, dur, ds in con.execute(q, ids):
        total += 1
        try:
            epoch = float(ts) if isinstance(ts, (int, float)) else datetime.datetime.fromisoformat(str(ts)).timestamp()
        except Exception:
            continue
        try:
            j = json.loads(ds)
        except Exception:
            continue
        title = (j.get('title') or '').strip() or '(无标题)'
        for k, since in cuts.items():
            if epoch >= since:
                agg[k][title] += dur or 0
    print(f'事件总数 {total}\n')
    for k in cuts:
        print(f'=== {k} 使用时长前 25 ===')
        for t, d in agg[k].most_common(25):
            print(f'{d/3600:7.1f}h | {t[:90]}')
        print()


def cmd_classify(args):
    root = args.dir
    if not os.path.isdir(root):
        sys.exit(f'目录不存在: {root}')
    cnt = collections.Counter()
    size = collections.Counter()
    by_top = collections.Counter()
    for dp, dns, fns in os.walk(root):
        parts = set(dp.split(os.sep))
        is_cache = bool(parts & CACHE_DIRS)
        rel = os.path.relpath(dp, root)
        top = rel.split(os.sep)[0] if rel != '.' else '(root)'
        for f in fns:
            p = os.path.join(dp, f)
            try:
                s = os.path.getsize(p)
            except OSError:
                continue
            ext = os.path.splitext(f)[1].lower()
            if is_cache:
                k = '运行缓存'
            elif s < 200 and ext == '.md':
                k = '空壳md<200B'
            elif ext in MEDIA_EXT:
                k = '多媒体/附件'
            elif ext in DOC_EXT:
                k = '文档/源码'
            else:
                k = '其他'
            cnt[k] += 1
            size[k] += s
            by_top[k] += 1
    print(f'目录 {root}')
    for k in ['运行缓存', '空壳md<200B', '多媒体/附件', '文档/源码', '其他']:
        print(f'{k:14} | {cnt[k]:7} 文件 | {human(size[k]):>10}')
    print(f'合计 {sum(cnt.values())} 文件 / {human(sum(size.values()))}')


def cmd_trash(args):
    try:
        from send2trash import send2trash
    except ImportError:
        sys.exit('需要 send2trash：pip install send2trash')
    paths = [p for p in args.paths if os.path.exists(p)]
    print(f'目标 {len(paths)} 项 / {len(args.paths) - len(paths)} 项不存在')
    if not args.yes:
        for p in paths:
            print('  [dry]', p)
        print('加 --yes 才真正送回收站')
        return
    ok, fail = 0, []
    for i in range(0, len(paths), args.batch):
        for p in paths[i:i+args.batch]:
            try:
                send2trash(p); ok += 1
            except Exception as e:
                fail.append((p, str(e)[:120]))
        print(f'  {min(i+args.batch, len(paths))}/{len(paths)} ok={ok}', flush=True)
    for p, e in fail:
        print('  FAIL', p, e)
    print(f'完成：{ok} 成功，{len(fail)} 失败（全部在回收站可还原）')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('rank', help='按 AW 使用时长排序')
    p.add_argument('--aw', default=os.path.expandvars(
        r'%LOCALAPPDATA%\activitywatch\activitywatch\aw-server\peewee-sqlite.v2.db'))
    p.set_defaults(func=cmd_rank)
    p = sub.add_parser('classify', help='按形态统计一个目录')
    p.add_argument('dir')
    p.set_defaults(func=cmd_classify)
    p = sub.add_parser('trash', help='分批送回收站，默认 dry-run')
    p.add_argument('paths', nargs='+')
    p.add_argument('--yes', action='store_true')
    p.add_argument('--batch', type=int, default=50)
    p.set_defaults(func=cmd_trash)
    args = ap.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
