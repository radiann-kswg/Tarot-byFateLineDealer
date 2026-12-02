#!/usr/bin/env python3
"""正本（SSOT）から、外部で使える自己完結スキルを生成する。

この執務室の外（別のプロジェクト、claude.ai、Codex、Muse Code など）でもタロット占いを
使えるように、`plugins/tarot-by-fateline-dealer/skills/` の下へ次の2本を組み立てる。

    tarot-reading/   … 占いそのもの（中立の口調）。抽選・陣形画像・資料・カード画像を同梱
    nishikino-mai/   … 錦野舞のペルソナ。占いは tarot-reading に任せる

各スキルの `SKILL.md` は手書き（このスクリプトは触らない）。
`scripts/`・`references/`・`assets/` は、このスクリプトが正本からコピーして作る**写し**であり、
編集中の正本は AGENTS.md §5 を参照し、変更を配布物へ反映するときにこのスクリプトを再実行する。

使い方（リポジトリのルートで）:
    python3 procedures/build_skills.py              # 写しを正本に合わせる
    python3 procedures/build_skills.py --check      # 食い違いがあれば一覧を出して終了コード1
    python3 procedures/build_skills.py --zip        # claude.ai アップロード用 zip を exports/skills/ へ
    python3 procedures/build_skills.py --install agents   # ~/.agents/skills へ（Codex・Muse Code）
    python3 procedures/build_skills.py --install claude   # ~/.claude/skills へ（Claude Code 単体）
"""
import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = ROOT / "plugins" / "tarot-by-fateline-dealer"
SKILLS_DIR = PLUGIN_DIR / "skills"
DEFAULT_ZIP_DIR = ROOT / "exports" / "skills"

SKILL_NAMES = ("tarot-reading", "nishikino-mai")

# スキルごとの「生成物を置くフォルダ」。ここに入っているものは全部このスクリプトの管轄。
GENERATED_DIRS = {
    "tarot-reading": ("scripts", "references", "assets"),
    "nishikino-mai": ("references",),
}

# 生成先（スキルフォルダからの相対） ← 正本（リポジトリ根からの相対）。
# render_spread.py は「スクリプトの1つ上」を基準に assets/cards-rws/ を探す。
COPIES = {
    "tarot-reading": (
        ("scripts/shuffle.py", "procedures/shuffle.py"),
        ("scripts/render_spread.py", "procedures/render_spread.py"),
        ("references/tarot-deck.md", "data/tarot-deck.md"),
        ("references/spreads.md", "data/spreads.md"),
        ("references/card-imagery.md", "data/card-imagery.md"),
        ("assets/cards-rws", "assets/cards-rws"),
    ),
    "nishikino-mai": (),
}

PERSONA_SOURCE = "roleplay.instructions.md"
PERSONA_TARGET = "references/persona.md"

TEXT_SUFFIXES = {".md", ".py", ".txt", ".json"}
IGNORED_NAMES = {"__pycache__", ".DS_Store", "Thumbs.db"}


def _ignored(path):
    return any(part in IGNORED_NAMES for part in path.parts) or path.suffix in {".pyc", ".pyo"}


def _iter_files(directory):
    for path in sorted(directory.rglob("*")):
        if path.is_file() and not _ignored(path.relative_to(directory)):
            yield path


def _persona_body(source):
    """ペルソナの正本から、執務室の中でしか意味を持たない冒頭部分を落とした本文を返す。

    落とすのは先頭の YAML フロントマター（applyTo）と、エージェントごとの読み込み経路を
    説明する HTML コメントだけ。本文は一字も変えない。
    """
    text = source.read_text(encoding="utf-8").replace("\r\n", "\n")
    text = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S)
    text = re.sub(r"\A\s*<!--.*?-->\s*", "", text, count=1, flags=re.S)
    return text.lstrip("\n")


def _generated_reference(source, text):
    header = (
        f"<!-- 自動生成：Tarot-byFateLineDealer の {source} を procedures/build_skills.py で取り込んだ資料です。"
        "このファイルは編集しないでください。 -->\n\n"
    )
    return (header + text).encode("utf-8"), source


def _reading_principles():
    rules = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    match = re.search(r"^## 4\. 占いの原則\n.*?(?=^## )", rules, flags=re.M | re.S)
    if not match:
        raise ValueError("AGENTS.md の §4「占いの原則」が見つかりません")
    return match.group(0).strip() + "\n"


def expected_files():
    """生成されるべきファイル {SKILLS_DIR からの相対Path: 正本の情報} を返す。

    値は (内容bytes, 正本の表示名)。
    """
    expected = {}
    for skill, pairs in COPIES.items():
        for target, source in pairs:
            src = ROOT / source
            if src.is_dir():
                for path in _iter_files(src):
                    rel = path.relative_to(src)
                    expected[Path(skill) / target / rel] = (path.read_bytes(), f"{source}/{rel.as_posix()}")
            else:
                expected[Path(skill) / target] = (src.read_bytes(), source)
    persona = _persona_body(ROOT / PERSONA_SOURCE)
    expected[Path("nishikino-mai") / PERSONA_TARGET] = _generated_reference(PERSONA_SOURCE, persona)

    procedure_source = "procedures/reading-procedure.md"
    procedure = (ROOT / procedure_source).read_text(encoding="utf-8").replace("](../data/", "](")
    expected[Path("tarot-reading/references/reading-procedure.md")] = _generated_reference(
        procedure_source, procedure,
    )
    expected[Path("tarot-reading/references/reading-principles.md")] = _generated_reference(
        "AGENTS.md", _reading_principles(),
    )
    return expected


def _normalized(path, data):
    """テキストは行末の違い（Windows の CRLF 作業ツリー）を無視して比べる。"""
    if path.suffix in TEXT_SUFFIXES:
        return data.replace(b"\r\n", b"\n")
    return data


def _actual_generated_files():
    actual = set()
    for skill, dirs in GENERATED_DIRS.items():
        for name in dirs:
            base = SKILLS_DIR / skill / name
            if base.is_dir():
                actual.update(p.relative_to(SKILLS_DIR) for p in _iter_files(base))
    return actual


def check():
    """正本と写しの食い違いを [(種類, 相対パス, 正本)] で返す。空なら一致。"""
    problems = []
    expected = expected_files()
    for rel, (data, source) in sorted(expected.items()):
        path = SKILLS_DIR / rel
        if not path.is_file():
            problems.append(("missing", rel.as_posix(), source))
        elif _normalized(path, path.read_bytes()) != _normalized(path, data):
            problems.append(("outdated", rel.as_posix(), source))
    for rel in sorted(_actual_generated_files() - set(expected)):
        problems.append(("extra", rel.as_posix(), "-"))
    for skill in SKILL_NAMES:
        if not (SKILLS_DIR / skill / "SKILL.md").is_file():
            problems.append(("missing", f"{skill}/SKILL.md", "手書き（生成対象外）"))
    return problems


def sync():
    """写しを正本に合わせる。変更したファイルの相対パスを返す。"""
    changed = []
    expected = expected_files()
    for rel, (data, _source) in sorted(expected.items()):
        path = SKILLS_DIR / rel
        if path.is_file() and _normalized(path, path.read_bytes()) == _normalized(path, data):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        changed.append(rel.as_posix())
    for rel in sorted(_actual_generated_files() - set(expected)):
        (SKILLS_DIR / rel).unlink()
        changed.append(f"{rel.as_posix()}（削除）")
    return changed


def build_zips(out_dir):
    """claude.ai / Claude Desktop にアップロードできる zip をスキルごとに作る。

    zip の中身は「スキル名のフォルダ」が根になる（claude.ai の要件）。
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for skill in SKILL_NAMES:
        skill_dir = SKILLS_DIR / skill
        zip_path = out_dir / f"{skill}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in _iter_files(skill_dir):
                archive.write(path, (Path(skill) / path.relative_to(skill_dir)).as_posix())
        written.append(zip_path)
    return written


INSTALL_TARGETS = {
    "agents": Path.home() / ".agents" / "skills",   # Codex・Muse Code が読む共通の場所
    "claude": Path.home() / ".claude" / "skills",   # Claude Code（プラグインを使わない場合）
}


def install(target_dir):
    """スキルを target_dir/<スキル名>/ へコピーする。既存の同名スキルは置き換える。"""
    target_dir = Path(target_dir).expanduser()
    installed = []
    for skill in SKILL_NAMES:
        dest = target_dir / skill
        if dest.exists():
            manifest = dest / "SKILL.md"
            head = manifest.read_text(encoding="utf-8", errors="replace")[:400] if manifest.is_file() else ""
            if f"name: {skill}" not in head:
                raise RuntimeError(f"{dest} は別のものに見えるので上書きしません。手で確認してください。")
            shutil.rmtree(dest)
        shutil.copytree(SKILLS_DIR / skill, dest,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "Thumbs.db"))
        installed.append(dest)
    return installed


def main(argv=None):
    p = argparse.ArgumentParser(description="正本から外部配布用のタロットスキルを生成する")
    p.add_argument("--check", action="store_true", help="生成せず、食い違いだけを調べる")
    p.add_argument("--zip", nargs="?", const=str(DEFAULT_ZIP_DIR), metavar="DIR",
                   help="claude.ai 用の zip を作る（既定：exports/skills/）")
    p.add_argument("--install", action="append", metavar="WHERE",
                   help="agents（~/.agents/skills）/ claude（~/.claude/skills）/ 任意のフォルダ。複数指定可")
    args = p.parse_args(argv)

    if args.check:
        problems = check()
        if problems:
            print("正本と生成物が食い違っています。`python3 procedures/build_skills.py` を実行してください。")
            for kind, rel, source in problems:
                print(f"  [{kind}] {rel}  ← {source}")
            return 1
        print("生成物は正本と一致しています。")
        return 0

    changed = sync()
    if changed:
        print(f"{len(changed)} 件を正本に合わせました:")
        for rel in changed[:12]:
            print(f"  {rel}")
        if len(changed) > 12:
            print(f"  ……ほか {len(changed) - 12} 件")
    else:
        print("生成物は最新です。")

    remaining = check()
    if remaining:
        for kind, rel, source in remaining:
            print(f"  [{kind}] {rel}  ← {source}", file=sys.stderr)
        return 1

    if args.zip:
        for path in build_zips(args.zip):
            print(f"zip: {path}")
    for where in args.install or []:
        target = INSTALL_TARGETS.get(where, Path(where))
        for path in install(target):
            print(f"インストール: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
