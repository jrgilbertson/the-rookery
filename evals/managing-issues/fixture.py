"""Stage the synthetic tracker selected for this case."""
import shutil
import subprocess
import sys
from pathlib import Path

PROVIDERS = {"password-reset-plus": "github", "follow-up-later": "linear", "mention-link": "linear"}


def main():
    dest, case = Path(sys.argv[1]), sys.argv[2]
    config = Path(".agents/managing-issues.json")
    (dest / config.parent).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).parent / "fixtures" / f"{PROVIDERS[case]}.json", dest / config)
    if len(sys.argv) == 4:
        validator = Path(sys.argv[3]) / "scripts/config_check.py"
        subprocess.run([sys.executable, "-I", validator, "--repo-root", dest, "--config", config], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
