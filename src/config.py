import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUTPUT = Path("output")
TOP_N = 5
MIN_SCORE = 7
WORKERS = 6
MAX_ATTEMPTS = 3  # 候选项最多重试次数,超限转入 rejected 终态
REJECTED_TTL_DAYS = 30  # rejected 记录保留天数,过期清理避免无界增长
BJ = timezone(timedelta(hours=8))


def today():
    return datetime.now(BJ).date().isoformat()


def options(name: str) -> list[str]:
    return list(dict.fromkeys(s.strip() for s in os.getenv(name, "").split(",") if s.strip()))


def repository():
    return os.getenv("GITHUB_REPOSITORY") or "zerokkcoder/im-indie-radar"


def site_url():
    owner, repo = repository().split("/")
    host = f"https://{owner}.github.io"
    default = host if repo.lower() == f"{owner.lower()}.github.io" else f"{host}/{repo}"
    return (os.getenv("SITE_URL") or default).rstrip("/")


def write_file(path: str | Path, content: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    _ = tmp.write_text(content, encoding="utf-8")
    _ = tmp.replace(path)
