"""GitHub Actions 入口：处理一个象棋 Issue。

Issue 标题：
    象棋|走棋|炮二平五|12    走一步棋，12 表示期望的手数
    象棋|新局                 开新局（房主随时可以，其他人要在对局结束后）

运行环境：GitHub Actions（ubuntu-latest，Python 3.12），不依赖第三方库。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.game import (  # noqa: E402
    MoveError,
    archive_game,
    legal_moves_for_state,
    load_state,
    play_move,
    result_text,
    save_state,
    side_text,
    start_new_game,
)
from engine.render import write_outputs  # noqa: E402

STATE_PATH = ROOT / "state" / "current.json"
GAMES_DIR = ROOT / "games"

MOVE_RE = re.compile(r"^象棋\|走棋\|(.+)\|(\d+)$")
NEW_GAME_RE = re.compile(r"^象棋\|新局$")


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"缺少环境变量 {name}")
    return value


def api(repo: str, method: str, path: str, payload: dict | None = None) -> dict:
    token = env("GITHUB_TOKEN")
    url = "https://api.github.com" + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "xiangqi-bot",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise RuntimeError(
            f"GitHub API {method} {path} -> {exc.code}: {body[:600]}"
        ) from exc


def react(repo: str, issue: int, content: str) -> None:
    try:
        api(repo, "POST", f"/repos/{repo}/issues/{issue}/reactions", {"content": content})
    except Exception as exc:  # 反应失败不影响主流程
        print("添加 reaction 失败：", exc)


def comment(repo: str, issue: int, body: str) -> None:
    api(repo, "POST", f"/repos/{repo}/issues/{issue}/comments", {"body": body})


def close(repo: str, issue: int) -> None:
    api(repo, "PATCH", f"/repos/{repo}/issues/{issue}", {"state": "closed"})


def run_git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def commit_and_push(message: str) -> None:
    branch = os.environ.get("DEFAULT_BRANCH", "main").strip() or "main"
    run_git("config", "user.name", "github-actions[bot]")
    run_git(
        "config",
        "user.email",
        "41898282+github-actions[bot]@users.noreply.github.com",
    )
    run_git("add", "--", "README.md", "assets/board.svg", "state/current.json", "games")

    status = run_git("status", "--porcelain").stdout.strip()
    if not status:
        print("没有需要提交的改动")
        return

    run_git("commit", "-m", message)

    last_error = ""
    for attempt in range(1, 4):
        push = run_git(
            "push", "origin", f"HEAD:refs/heads/{branch}", check=False
        )
        if push.returncode == 0:
            print("已推送")
            return
        last_error = push.stderr
        print(f"第 {attempt} 次 push 失败：", last_error)
        if attempt < 3:
            pull = run_git(
                "pull", "--rebase", "--autostash", "origin", branch, check=False
            )
            if pull.returncode != 0:
                print("git pull 失败：", pull.stderr)
                run_git("rebase", "--abort", check=False)
            time.sleep(2)
    raise RuntimeError(f"git push 连续失败：{last_error}")


def repo_url(repo: str) -> str:
    return f"https://github.com/{repo}"


def handle_move(
    state: dict,
    repo: str,
    owner: str,
    user: str,
    issue: int,
    notation: str,
    expected_ply: int,
) -> dict:
    if state.get("result"):
        raise MoveError("over", "对局已经结束，请先开新局。")
    if expected_ply != len(state.get("moves", [])):
        raise MoveError(
            "stale",
            "局面已经变化（可能有人先走了一步），请刷新 README 重新选择。",
        )
    if (state.get("last_mover") or "").lower() == user.lower():
        raise MoveError("same-user", "你刚刚走过一步，不能连续走两步，等别人走一手吧。")

    result = play_move(state, notation, user, issue, owner)

    if state.get("result"):
        archive_game(state, GAMES_DIR)

    write_outputs(state, repo, owner, ROOT)
    save_state(STATE_PATH, state)

    if state.get("result"):
        body = (
            f"@{user} 走棋成功：**{notation}**。\n\n"
            f"对局结束：**{result_text(state['result'])}**。\n\n"
            f"[查看棋盘]({repo_url(repo)}) · 可以开新局了。"
        )
    else:
        check = "，**将军！**" if result.in_check else ""
        body = (
            f"@{user} 走棋成功：**{notation}**。\n\n"
            f"现在轮到 **{side_text(state['turn'])}** 走{check}\n\n"
            f"[查看棋盘]({repo_url(repo)})"
        )
    return {"body": body, "message": f"{user} 走 {notation}"}


def handle_new_game(
    state: dict,
    repo: str,
    owner: str,
    user: str,
    issue: int,
) -> dict:
    over = bool(state.get("result"))
    is_owner = user.lower() == owner.lower()
    if not over and not is_owner:
        raise MoveError(
            "not-owner",
            "只有房主可以在对局进行中开新局；对局结束后任何人都可以开新局。",
        )

    had_moves = bool(state.get("moves"))
    if had_moves and not state.get("archived"):
        archive_game(state, GAMES_DIR)

    if not had_moves and not over:
        return {
            "body": f"@{user} 棋局已经在初始状态，红方先行。\n\n[查看棋盘]({repo_url(repo)})",
            "message": None,
        }

    fresh = start_new_game(state)
    fresh["handled_issues"] = (fresh.get("handled_issues", []) + [issue])[-200:]
    fresh["last_issue"] = issue
    write_outputs(fresh, repo, owner, ROOT)
    save_state(STATE_PATH, fresh)
    return {
        "body": (
            f"@{user} 新局已开始，红方先行。\n\n"
            f"上一局已归档到 `games/`。\n\n[查看棋盘]({repo_url(repo)})"
        ),
        "message": f"{user} 开新局",
    }


def main() -> int:
    title = env("ISSUE_TITLE")
    issue = int(env("ISSUE_NUMBER"))
    user = env("ISSUE_USER")
    repo = env("REPOSITORY")
    owner = repo.split("/")[0]

    state = load_state(STATE_PATH)

    if issue in state.get("handled_issues", []):
        print(f"Issue #{issue} 已经处理过，直接关闭")
        comment(repo, issue, f"@{user} 这个 Issue 已经处理过了，棋盘以最新状态为准。")
        close(repo, issue)
        return 0

    react(repo, issue, "eyes")

    try:
        move_match = MOVE_RE.match(title)
        if move_match:
            notation = move_match.group(1).strip()
            expected_ply = int(move_match.group(2))
            outcome = handle_move(
                state, repo, owner, user, issue, notation, expected_ply
            )
            commit_and_push(outcome["message"])
            comment(repo, issue, outcome["body"])
        elif NEW_GAME_RE.match(title):
            outcome = handle_new_game(state, repo, owner, user, issue)
            if outcome["message"]:
                commit_and_push(outcome["message"])
            comment(repo, issue, outcome["body"])
        else:
            raise MoveError(
                "title",
                "无法识别这个 Issue 标题。请从 README 里的走法链接进入。",
            )
    except MoveError as exc:
        print("走棋失败：", exc.code, exc.message)
        react(repo, issue, "confused")
        comment(repo, issue, f"@{user} {exc.message}")
    except Exception as exc:  # 未预期的错误
        print("处理异常：", repr(exc))
        react(repo, issue, "confused")
        try:
            comment(
                repo,
                issue,
                f"@{user} 处理这一步时出错了，请稍后重试。\n\n"
                f"错误信息：`{type(exc).__name__}`（详情见 Actions 日志）",
            )
        except Exception as comment_exc:
            print("写入错误评论也失败了：", repr(comment_exc))
        close(repo, issue)
        return 1

    close(repo, issue)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
