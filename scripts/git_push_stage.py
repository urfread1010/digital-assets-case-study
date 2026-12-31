#!/usr/bin/env python3
"""用本地 git push 覆盖上云，避免批量 API 把已 base64 内容二次编码。

实测踩坑：GitHub 的 git/trees POST 与 contents PUT 若传入已 base64 的 content，
会把 base64 文本再编码一层，云端看似成功、实为乱码。改用本地 git 覆盖写 + push，
再用 cloud_verify.py 逐 blob SHA 核验。

用法：
  python git_push_stage.py --repo <owner/name> --local <本地目录> --prefix <云端前缀> --stage <临时工作目录>
  （默认 dry-run，加 --yes 才真正 push）
"""
import argparse
import os
import shutil
import subprocess
import sys

SKIP = {'.git', '__pycache__', '.idea', '.vscode'}


def run(cmd, cwd=None):
    return subprocess.check_output(cmd, cwd=cwd, stderr=subprocess.STDOUT)


def long_path(p):
    p = os.path.abspath(p)
    return p if p.startswith('\\\\?\\') else '\\\\?\\' + p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', required=True)
    ap.add_argument('--local', required=True)
    ap.add_argument('--prefix', required=True, help='云端目标前缀，如 local-leftovers')
    ap.add_argument('--stage', required=True, help='本地临时 clone 目录（用完可删）')
    ap.add_argument('--message', default='Archive text files')
    ap.add_argument('--yes', action='store_true')
    args = ap.parse_args()

    files = []
    for root, dirs, names in os.walk(long_path(args.local)):
        dirs[:] = [d for d in dirs if d not in SKIP]
        real_root = root[4:] if root.startswith('\\\\?\\') else root
        for n in names:
            full = os.path.join(real_root, n)
            rel = os.path.relpath(full, args.local)
            files.append((rel.replace(os.sep, '/'), full))
    total = sum(os.path.getsize(long_path(f)) for _, f in files)
    print(f'计划 {len(files)} 文件 / {total/1048576:.2f} MB -> {args.repo}/{args.prefix}')
    if not args.yes:
        print('加 --yes 才执行 git push')
        return

    os.makedirs(args.stage, exist_ok=True)
    run(['git', 'init', '-q'], args.stage)
    run(['git', 'config', 'core.longpaths', 'true'], args.stage)
    run(['git', 'config', 'core.quotepath', 'false'], args.stage)
    url = f'https://github.com/{args.repo}.git'
    run(['git', '-c', 'http.version=HTTP/1.1', 'fetch', '-q', '--depth=1', url, 'main'], args.stage)
    run(['git', 'checkout', '-q', '-B', 'main', 'FETCH_HEAD'], args.stage)

    for rel, src in files:
        dst = os.path.abspath(os.path.join(args.stage, args.prefix, rel))
        os.makedirs(long_path(os.path.dirname(dst)), exist_ok=True)
        with open(long_path(src), 'rb') as f:
            data = f.read()
        with open(long_path(dst), 'wb') as f:
            f.write(data)

    run(['git', 'add', '-A'], args.stage)
    try:
        run(['git', '-c', 'user.name=archive-bot', '-c', 'user.email=archive-bot@users.noreply.github.com',
             'commit', '-q', '-m', args.message], args.stage)
    except subprocess.CalledProcessError:
        print('NO CHANGE：云端已与本地一致')
        return
    out = run(['git', '-c', 'http.version=HTTP/1.1', 'push', '-q', '-u', url, 'main:main'], args.stage)
    print('PUSH OK:', out.decode('utf-8', 'replace').strip()[-200:])
    print('下一步：python cloud_verify.py --repo', args.repo,
          '--local', args.local, '--prefix', args.prefix, '--list-missing')


if __name__ == '__main__':
    main()
