#!/usr/bin/env python3
"""云端权威闸门：逐 git blob SHA 核验本地文件与 GitHub 仓库树一致。

只报告，不删任何东西。核验通过后才由人决定是否清本机。
Windows 上 git 默认把 CRLF 归一为 LF，因此比对时允许 CRLF→LF 等价。

用法：
  python cloud_verify.py --repo <owner/name> --local <本地目录> [--prefix <云端前缀>]
  python cloud_verify.py --repo <owner/name> --local <本地目录> --list-missing
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

SKIP = {'.git', '__pycache__', '.idea', '.vscode', '.pytest_cache'}


def git_sha(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def long_path(p):
    p = os.path.abspath(p)
    return p if p.startswith('\\\\?\\') else '\\\\?\\' + p


def remote_tree(repo, ref):
    out = subprocess.check_output(
        ['gh', 'api', f'repos/{repo}/git/trees/{ref}?recursive=1', '--jq', '.tree[] | select(.type=="blob") | [.path, .sha] | @tsv'],
        text=True, encoding='utf-8')
    return dict(line.split('\t') for line in out.strip().splitlines() if '\t' in line)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', required=True, help='GitHub 仓库，如 owner/name')
    ap.add_argument('--ref', default='main')
    ap.add_argument('--local', required=True, help='要核验的本地目录')
    ap.add_argument('--prefix', default='', help='云端路径前缀，如 local-leftovers')
    ap.add_argument('--list-missing', action='store_true', help='逐条列出云端未命中的文件')
    args = ap.parse_args()

    cloud = remote_tree(args.repo, args.ref)
    by_name = {}
    for path, sha in cloud.items():
        if not args.prefix or path.startswith(args.prefix.rstrip('/') + '/'):
            by_name.setdefault(os.path.basename(path).lower(), []).append((path, sha))

    ok = mismatch = missing = 0
    for root, dirs, files in os.walk(long_path(args.local)):
        dirs[:] = [d for d in dirs if d not in SKIP]
        real_root = root[4:] if root.startswith('\\\\?\\') else root
        for name in files:
            p = os.path.join(real_root, name)
            try:
                with open(long_path(p), 'rb') as f:
                    data = f.read()
            except OSError as e:
                print('READ FAIL', p, e)
                missing += 1
                continue
            h = git_sha(data)
            h_lf = git_sha(data.replace(b'\r\n', b'\n'))
            cands = by_name.get(name.lower(), [])
            if h in [s for _, s in cands] or h_lf in [s for _, s in cands]:
                ok += 1
            elif cands and args.list_missing:
                print('MISMATCH', os.path.relpath(p, args.local))
                mismatch += 1
            else:
                if args.list_missing:
                    print('MISSING  ', os.path.relpath(p, args.local))
                missing += 1

    print(f'核验 {args.repo}: 一致 {ok} / 不符 {mismatch} / 云端无 {missing}')
    if ok and not missing and not mismatch:
        print('云端权威成立：此时才允许清理对应本机副本')


if __name__ == '__main__':
    main()
