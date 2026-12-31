#!/usr/bin/env python3
"""分批把已确权的目标送系统回收站：长路径兜底、默认 dry-run、个人目录提醒。

只在 cloud_verify.py 确认云端权威（或明确判定可重建 / 冗余）之后使用。
回收站可还原，但**不是缓冲**：进了回收站，文件名就从 Everything 索引里消失了。

用法：
  python cleanup.py <path1> <path2> ...          # dry-run
  python cleanup.py <path1> ... --yes --batch 10 # 分批执行
"""
import argparse
import os
import sys

PERSONAL_HINT = ('desktop', 'downloads', 'documents')


def long_path(p):
    p = os.path.abspath(p)
    return p if p.startswith('\\\\?\\') else '\\\\?\\' + p


def trash_one(p):
    from send2trash import send2trash
    try:
        send2trash(p)
        return True
    except Exception:
        pass
    try:
        send2trash(long_path(p))
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--yes', action='store_true')
    ap.add_argument('--batch', type=int, default=10, help='每批最多几项，默认 10')
    args = ap.parse_args()

    from send2trash import send2trash  # noqa: F401  提前报错，避免 dry-run 后才提示缺依赖
    paths = [p for p in args.paths if os.path.exists(p)]
    print(f'目标 {len(paths)} 项 / 不存在 {len(args.paths) - len(paths)} 项')
    if any(any(h in p.lower() for h in PERSONAL_HINT) for p in paths):
        print('注意：包含桌面 / 下载 / 文档等个人目录，执行前请先列出全部路径并取得本人明确确认。')
    if not args.yes:
        for p in paths:
            print('  [dry]', p)
        print('加 --yes 才真正送回收站')
        return

    ok, fail = 0, []
    for i in range(0, len(paths), args.batch):
        batch = paths[i:i + args.batch]
        for p in batch:
            if trash_one(p):
                ok += 1
            else:
                fail.append(p)
        print(f'  批次 {i//args.batch + 1}: {min(i+args.batch, len(paths))}/{len(paths)} ok={ok}', flush=True)
        if fail:
            print('  有失败项，立即停止后续批次')
            break
    for p in fail:
        print('  FAIL', p)
    print(f'完成：{ok} 成功 / {len(fail)} 失败（成功项均在系统回收站可还原）')
    if fail:
        sys.exit(1)


if __name__ == '__main__':
    main()
