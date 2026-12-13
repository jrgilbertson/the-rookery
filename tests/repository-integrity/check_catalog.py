#!/usr/bin/env python3
"""Prove the catalog door rejects a malformed skill package."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CATALOG_CHECK = ROOT / "scripts/checks/catalog.sh"
PACKAGE_CHECK = ROOT / "scripts/checks/skill_packages.rb"


def run_catalog(repository: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "scripts/checks/catalog.sh"],
        cwd=repository,
        capture_output=True,
        text=True,
        check=False,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="rookery-catalog-check-") as temporary:
        repository = Path(temporary) / "repository"
        check_directory = repository / "scripts/checks"
        skill_directory = repository / "skills/example-skill"
        check_directory.mkdir(parents=True)
        skill_directory.mkdir(parents=True)
        shutil.copy2(CATALOG_CHECK, check_directory / "catalog.sh")
        shutil.copy2(PACKAGE_CHECK, check_directory / "skill_packages.rb")
        subprocess.run(["git", "init", "-q", repository], check=True)
        (repository / "README.md").write_text(
            "- [example-skill](skills/example-skill/SKILL.md).\n",
            encoding="utf-8",
        )

        valid_skill = "---\nname: example-skill\ndescription: Use for a fixture.\n---\n\n# Example\n"
        (skill_directory / "SKILL.md").write_text(valid_skill, encoding="utf-8")
        valid = run_catalog(repository)
        if valid.returncode != 0:
            raise AssertionError(f"valid package failed: {valid.stderr}")
        if "skill-package: skills/example-skill (2/500 body lines)\n" not in valid.stdout:
            raise AssertionError(f"passing package did not report its body line count: {valid.stdout!r}")

        frontmatter = "---\nname: example-skill\ndescription: Use for a fixture.\n---\n"
        (skill_directory / "SKILL.md").write_text(frontmatter + "line\n" * 500, encoding="utf-8")
        at_limit = run_catalog(repository)
        if at_limit.returncode != 0 or "(500/500 body lines)" not in at_limit.stdout:
            raise AssertionError(f"500-line body did not pass with its count: {at_limit.stderr}")

        (skill_directory / "SKILL.md").write_text(frontmatter + "line\n" * 501, encoding="utf-8")
        over_limit = run_catalog(repository)
        if over_limit.returncode != 1 or "body exceeds 500 lines" not in over_limit.stderr:
            raise AssertionError("501-line body passed the catalog door")
        (skill_directory / "SKILL.md").write_text(valid_skill, encoding="utf-8")

        readme = repository / "README.md"
        readme_contents = readme.read_text(encoding="utf-8")
        readme.write_text("# No skills listed\n", encoding="utf-8")
        unlisted = run_catalog(repository)
        if unlisted.returncode != 1 or "README skill list does not match skills/" not in unlisted.stderr:
            raise AssertionError("unlisted skill package did not fail the catalog door")
        readme.write_text(readme_contents, encoding="utf-8")

        renamed_skill = valid_skill.replace("name: example-skill", "name: other-skill")
        (skill_directory / "SKILL.md").write_text(renamed_skill, encoding="utf-8")
        renamed = run_catalog(repository)
        if renamed.returncode != 1 or "does not match directory" not in renamed.stderr:
            raise AssertionError("skill name that differs from its directory passed the catalog door")

        malformed_skill = valid_skill.replace("description:", "owner: synthetic\ndescription:")
        (skill_directory / "SKILL.md").write_text(malformed_skill, encoding="utf-8")
        malformed = run_catalog(repository)
        if malformed.returncode != 1 or "unexpected frontmatter field" not in malformed.stderr:
            raise AssertionError("malformed package did not fail the catalog door")

        invalid_optional_fields = (
            ("license: false", "license must be text when present"),
            ("license: null", "license must be text when present"),
            ("license: 123", "license must be text when present"),
            (
                "compatibility: false",
                "compatibility must be text of at most 500 characters",
            ),
            (
                "compatibility: null",
                "compatibility must be text of at most 500 characters",
            ),
            (
                "compatibility: 123",
                "compatibility must be text of at most 500 characters",
            ),
            ("metadata: false", "metadata must contain only string keys and values"),
            ("metadata: null", "metadata must contain only string keys and values"),
            ("metadata: []", "metadata must contain only string keys and values"),
        )
        for field, expected_error in invalid_optional_fields:
            invalid_skill = valid_skill.replace("---\n\n# Example", f"{field}\n---\n\n# Example")
            (skill_directory / "SKILL.md").write_text(invalid_skill, encoding="utf-8")
            invalid = run_catalog(repository)
            if invalid.returncode != 1 or expected_error not in invalid.stderr:
                raise AssertionError(f"invalid optional field passed: {field}")

        (skill_directory / "SKILL.md").write_text(valid_skill, encoding="utf-8")

        scripts_directory = skill_directory / "scripts"
        scripts_directory.mkdir()
        helper_script = scripts_directory / "helper.py"
        helper_script.write_text("#!/usr/bin/env python3\nprint('ok')\n", encoding="utf-8")
        helper_script.chmod(0o644)
        non_exec_shebang = run_catalog(repository)
        if (
            non_exec_shebang.returncode != 1
            or "skills/example-skill/scripts/helper.py" not in non_exec_shebang.stderr
            or "shebang script must be executable" not in non_exec_shebang.stderr
        ):
            raise AssertionError(
                f"non-executable shebang script passed the catalog door: {non_exec_shebang.stderr!r}"
            )

        helper_script.chmod(0o755)
        exec_shebang = run_catalog(repository)
        if exec_shebang.returncode != 0:
            raise AssertionError(f"executable shebang script failed: {exec_shebang.stderr}")

        non_shebang_files = (
            ("README.md", b"# Helper docs\n"),
            ("empty.txt", b""),
            ("leading_space.sh", b" #!/bin/sh\necho ok\n"),
            ("binary.bin", b"\x00#!/bin/sh\n"),
        )
        for filename, contents in non_shebang_files:
            non_shebang = scripts_directory / filename
            non_shebang.write_bytes(contents)
            non_shebang.chmod(0o644)
        non_shebang_result = run_catalog(repository)
        if non_shebang_result.returncode != 0:
            raise AssertionError(
                f"non-shebang files without executable bit failed: {non_shebang_result.stderr}"
            )

        nested_directory = scripts_directory / "nested"
        nested_directory.mkdir()
        nested_script = nested_directory / "helper.sh"
        nested_script.write_text("#!/usr/bin/env bash", encoding="utf-8")
        nested_script.chmod(0o644)
        nested_non_exec = run_catalog(repository)
        if (
            nested_non_exec.returncode != 1
            or "skills/example-skill/scripts/nested/helper.sh" not in nested_non_exec.stderr
            or "shebang script must be executable" not in nested_non_exec.stderr
        ):
            raise AssertionError(
                f"nested non-executable shebang script passed the catalog door: {nested_non_exec.stderr!r}"
            )

        helper_script.chmod(0o644)
        multiple_non_exec = run_catalog(repository)
        if (
            multiple_non_exec.returncode != 1
            or "skills/example-skill/scripts/helper.py" not in multiple_non_exec.stderr
            or "skills/example-skill/scripts/nested/helper.sh" not in multiple_non_exec.stderr
        ):
            raise AssertionError(
                f"multiple non-executable shebang scripts did not all report: {multiple_non_exec.stderr!r}"
            )
        shutil.rmtree(scripts_directory)

        external_skill = Path(temporary) / "external-SKILL.md"
        external_skill.write_text(valid_skill, encoding="utf-8")
        (skill_directory / "SKILL.md").unlink()
        (skill_directory / "SKILL.md").symlink_to(external_skill)
        symlinked = run_catalog(repository)
        if symlinked.returncode != 1 or "must not be a symlink" not in symlinked.stderr:
            raise AssertionError("symlinked skill package did not fail the catalog door")

        (skill_directory / "SKILL.md").unlink()
        (skill_directory / "skill.md").write_text(valid_skill, encoding="utf-8")
        miscased = subprocess.run(
            ["ruby", "scripts/checks/skill_packages.rb", "skills/example-skill"],
            cwd=repository,
            capture_output=True,
            text=True,
            check=False,
        )
        if miscased.returncode != 1 or "entry filename must be exactly SKILL.md" not in miscased.stderr:
            raise AssertionError("miscased skill entry filename did not fail the package check")

    print(
        "PASS: catalog door reports body line counts, enforces the 500-line body cap, "
        "and rejects unlisted, misnamed, malformed, symlinked, miscased skill packages, "
        "and non-executable shebang scripts"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
