import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import build_skills

ROOT = build_skills.ROOT
SKILLS_DIR = build_skills.SKILLS_DIR
NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CLAUDE_AI_DESCRIPTION_LIMIT = 200  # claude.ai にアップロードできる description の上限


def frontmatter(skill):
    text = (SKILLS_DIR / skill / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    match = re.match(r"\A---\n(.*?)\n---\n", text, flags=re.S)
    assert match, f"{skill}/SKILL.md にフロントマターがありません"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, text[match.end():]


class GeneratedBundleTests(unittest.TestCase):
    def test_generated_files_match_ssot(self):
        problems = build_skills.check()
        self.assertEqual(
            problems, [],
            "正本と生成物が食い違っています。`python3 procedures/build_skills.py` を実行してください。",
        )

    def test_persona_drops_workspace_only_header(self):
        persona = (SKILLS_DIR / "nishikino-mai" / build_skills.PERSONA_TARGET).read_text(encoding="utf-8")
        self.assertTrue(persona.startswith("<!-- 自動生成"))
        self.assertNotIn("applyTo", persona)
        self.assertNotIn("chat.includeReferencedInstructions", persona)
        self.assertIn("# 命令文", persona)
        self.assertIn("錦野舞", persona)
        self.assertIn("roleplay.instructions.md", persona.splitlines()[0])

    def test_reading_references_work_without_the_workspace(self):
        references = SKILLS_DIR / "tarot-reading" / "references"
        principles = (references / "reading-principles.md").read_text(encoding="utf-8")
        self.assertIn("## 4. 占いの原則", principles)
        self.assertNotIn("\n## 5.", principles)
        procedure = (references / "reading-procedure.md").read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)]+\.md)\)", procedure):
            self.assertTrue((references / link).is_file(), link)


class SkillManifestTests(unittest.TestCase):
    def test_each_skill_has_valid_frontmatter(self):
        for skill in build_skills.SKILL_NAMES:
            with self.subTest(skill=skill):
                fields, body = frontmatter(skill)
                self.assertEqual(fields.get("name"), skill)
                self.assertRegex(skill, NAME_PATTERN)
                description = fields.get("description", "")
                self.assertTrue(description)
                self.assertLessEqual(len(description), CLAUDE_AI_DESCRIPTION_LIMIT)
                self.assertNotRegex(description, r"[<>]")
                self.assertLess(len(body.splitlines()), 500)

    def test_plugin_manifests_agree(self):
        plugin_dir = build_skills.PLUGIN_DIR
        claude = json.loads((plugin_dir / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        codex = json.loads((plugin_dir / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(claude["name"], plugin_dir.name)
        self.assertEqual(codex["name"], plugin_dir.name)
        self.assertEqual(claude["version"], codex["version"])
        self.assertTrue((plugin_dir / codex["skills"]).is_dir())

    def test_marketplaces_point_at_the_plugin(self):
        # Claude Code も Codex も、source のパスをマーケットプレイスの根（=リポジトリ根）基準で解決する
        claude = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        codex = json.loads((ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        claude_paths = [entry["source"] for entry in claude["plugins"]]
        codex_paths = [entry["source"]["path"] for entry in codex["plugins"]]
        for path in claude_paths + codex_paths:
            with self.subTest(path=path):
                self.assertTrue(path.startswith("./"))
                self.assertEqual((ROOT / path).resolve(), build_skills.PLUGIN_DIR.resolve())


class BundledScriptTests(unittest.TestCase):
    """同梱スクリプトが、リポジトリの外に置かれても動くこと。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.skill = self.tmp / "installed" / "tarot-reading"
        shutil.copytree(SKILLS_DIR / "tarot-reading", self.skill)
        self.work = self.tmp / "elsewhere"
        self.work.mkdir()

    def run_script(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONIOENCODING"] = "utf-8"
        return subprocess.run(
            [sys.executable, *map(str, args)], cwd=self.work, env=env,
            capture_output=True, text=True, encoding="utf-8",
        )

    def test_shuffle_draws_from_the_bundle(self):
        result = self.run_script(self.skill / "scripts" / "shuffle.py", "--spread", "celtic", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        cards = json.loads(result.stdout)
        self.assertEqual(len(cards), 10)
        self.assertEqual(len({c["card"] for c in cards}), 10)
        for card in cards:
            self.assertTrue((self.skill / card["image"]).is_file(), card["image"])

    def test_render_spread_works_from_the_bundle(self):
        out = self.work / "spread.png"
        draw = self.work / "draw.json"
        result = self.run_script(
            self.skill / "scripts" / "render_spread.py", "--draw", "--spread", "three",
            "--json-out", draw, "--title", "テスト", "--out", out,
        )
        if result.returncode != 0 and "日本語フォント" in result.stderr:
            self.skipTest("この環境には日本語フォントがありません")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.is_file())
        self.assertEqual(len(json.loads(draw.read_text(encoding="utf-8"))), 3)


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_zip_has_the_skill_folder_at_its_root(self):
        for path in build_skills.build_zips(self.tmp):
            skill = path.stem
            with self.subTest(skill=skill), zipfile.ZipFile(path) as archive:
                names = archive.namelist()
                self.assertIn(f"{skill}/SKILL.md", names)
                self.assertTrue(all(name.startswith(f"{skill}/") for name in names))
                self.assertFalse(any("__pycache__" in name for name in names))

    def test_install_copies_both_skills(self):
        installed = build_skills.install(self.tmp)
        self.assertEqual([p.name for p in installed], list(build_skills.SKILL_NAMES))
        for skill in build_skills.SKILL_NAMES:
            self.assertTrue((self.tmp / skill / "SKILL.md").is_file())
        # 2回目は同名スキルを置き換えるだけで、失敗しない
        build_skills.install(self.tmp)

    def test_install_refuses_to_overwrite_something_else(self):
        foreign = self.tmp / "tarot-reading"
        foreign.mkdir()
        (foreign / "SKILL.md").write_text("---\nname: someone-elses-skill\n---\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            build_skills.install(self.tmp)
        self.assertIn("someone-elses-skill", (foreign / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
