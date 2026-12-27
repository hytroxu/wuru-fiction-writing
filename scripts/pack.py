# -*- coding: utf-8 -*-
"""Skill 包结构自检 / 打包（v9.7.0 · 防「目录层级超限」解析失败）。

Skill 包只接受两级目录：根目录 / 二级目录 / 文件。
本脚本做三件事：
  1. 校验：任何深度 > 2 的路径、__pycache__、*.pyc / *.bak / *.tmp、.DS_Store 都算不合规（exit 2）。
  2. 报告：列出二级目录与文件数，给出结论 PACK: OK / PACK: FAIL。
  3. 打包（可选 --out x.zip）：自动排除缓存、垃圾文件与 *.zip 本身，zip 内保持原相对路径。

用法：
  python scripts/pack.py                 # 只校验
  python scripts/pack.py --out ../x.zip  # 校验通过后打包（建议输出到 skill 目录之外）
  python scripts/pack.py --quiet         # 只输出结论行

v9.7.0 修复：--out 指向 skill 目录内时，旧版会在写入过程中把正在生成的 zip 再次收进包里，
导致无限自嵌套（实测产出 1.19 GB 的坏包）。现在输出文件自身与所有 *.zip 一律跳过。
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))   # scripts
ROOT = os.path.dirname(HERE)                        # skill 根目录

BAD_DIRS = {"__pycache__", ".git", ".idea", ".vscode"}
BAD_EXT = {".pyc", ".pyo", ".bak", ".tmp"}
BAD_FILES = {".DS_Store", "Thumbs.db"}
PACK_EXT = {".zip"}                                 # 打包产物，永远不进包


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def scan():
    """返回 (违规清单, 二级目录文件统计)。违规 = 深度>2 或缓存/垃圾。"""
    bad = []
    stats = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        # 剪掉缓存/版本控制目录（它们本身也违规，单独记录）
        for d in list(dirnames):
            if d in BAD_DIRS:
                bad.append(("缓存/隐藏目录", rel(os.path.join(dirpath, d)), "删除后再打包"))
                dirnames.remove(d)
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in PACK_EXT:
                continue                    # zip 是打包产物，不算内容、不算违规
            full = os.path.join(dirpath, fn)
            r = rel(full)
            depth = r.count("/")           # 根下文件=0；二级目录下文件=1
            if fn in BAD_FILES or os.path.splitext(fn)[1].lower() in BAD_EXT:
                bad.append(("垃圾/缓存文件", r, "删除后再打包"))
                continue
            if depth > 1:
                bad.append(("目录层级超限", r, "最多两级目录（根/二级/文件）"))
            # 统计二级目录
            parts = r.split("/")
            if len(parts) >= 2:
                stats[parts[0]] = stats.get(parts[0], 0) + 1
    return bad, stats


def main():
    quiet = "--quiet" in sys.argv
    out = None
    if "--out" in sys.argv:
        i = sys.argv.index("--out")
        if i + 1 >= len(sys.argv):
            print("用法错误：--out 后面要跟 zip 路径")
            return 1
        out = sys.argv[i + 1]

    bad, stats = scan()

    if not quiet:
        print("=== Skill 包结构自检 ===")
        print("根目录：", ROOT)
        print("二级目录文件数：")
        for d in sorted(stats):
            print("  %-12s %d" % (d, stats[d]))
        root_files = [f for f in os.listdir(ROOT)
                      if os.path.isfile(os.path.join(ROOT, f))
                      and os.path.splitext(f)[1].lower() not in PACK_EXT]
        print("根目录文件：", ", ".join(sorted(root_files)) or "(无)")
        print()

    if bad:
        print("=== 违规 %d 处 ===" % len(bad))
        for kind, path, fix in bad:
            print("  ✗ [%s] %s —— %s" % (kind, path, fix))
        print("PACK: FAIL")
        return 2

    if not quiet:
        print("两级目录结构合规，无缓存/垃圾文件。")

    if out:
        out_abs = os.path.abspath(out)
        root_name = os.path.basename(ROOT.rstrip("\\/"))
        n = 0
        with zipfile.ZipFile(out_abs, "w", zipfile.ZIP_DEFLATED) as z:
            for dirpath, dirnames, filenames in os.walk(ROOT):
                dirnames[:] = [d for d in dirnames if d not in BAD_DIRS]
                for fn in filenames:
                    if fn in BAD_FILES or os.path.splitext(fn)[1].lower() in BAD_EXT:
                        continue
                    if os.path.splitext(fn)[1].lower() in PACK_EXT:
                        continue                    # 不把 zip 装进 zip
                    full = os.path.join(dirpath, fn)
                    if os.path.abspath(full) == out_abs:
                        continue                    # 不把自己装进自己
                    arc = os.path.join(root_name, rel(full)).replace("\\", "/")
                    z.write(full, arc)
                    n += 1
        if not quiet:
            print("已打包 %d 个文件 → %s" % (n, out_abs))

    # v9.10.1：区分「只校验」与「已打包」——旧版两种情况都打 PACK: OK，
    # 跑完检查就以为包已更新（实测踩过：zip 还是上一轮的旧包）。
    if out:
        print("PACK: OK（已生成 zip：%s）" % os.path.basename(out_abs))
    elif quiet:
        print("PACK: OK")
    else:
        print("PACK: OK（仅校验，未生成 zip —— 要打包请加 --out 路径）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
