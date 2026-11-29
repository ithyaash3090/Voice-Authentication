"""
Automated Sprint Issue Publisher and Teammate Notifier
Publishes the next batch of issues to GitHub, sends notification comments to assignees, and updates sprint_schedule.json.
"""

import json
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEDULE_FILE = os.path.join(BASE_DIR, "scripts", "sprint_schedule.json")


def load_schedule():
    with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_schedule(data):
    with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def notify_assignee(issue_url, issue_data):
    assignee = issue_data.get("assignee")
    title = issue_data.get("title")
    branch = issue_data.get("branch", "issue-branch")
    directory = issue_data.get("directory", "")

    # Inform all repository members (@ithyaash3090 and @rohitravi24)
    members = ["ithyaash3090", "rohitravi24"]
    other_members = [m for m in members if m != assignee]
    collab_tag = f" (cc @{other_members[0]})" if other_members else ""

    comment_body = (
        f"Hi @{assignee}{collab_tag},\n\n"
        f"This task is ready for implementation: **{title}**.\n\n"
        f"Recommended branch setup:\n"
        f"```bash\n"
        f"git checkout main\n"
        f"git pull origin main\n"
        f"git checkout -b {branch}\n"
        f"```\n\n"
        f"Primary directory: `{directory}`\n\n"
        f"Please commit and push your changes to `{branch}` and open a Pull Request once tests pass."
    )

    cmd = ["gh", "issue", "comment", issue_url, "--body", comment_body]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0:
        print(f"Sent notification comment to @{assignee} and collaborators on {issue_url}")
    else:
        print(f"Failed to post comment on {issue_url}: {res.stderr}", file=sys.stderr)


def publish_next_batch():
    schedule = load_schedule()
    batches = schedule.get("batches", [])

    next_batch = None
    for batch in batches:
        if batch.get("status") == "pending":
            next_batch = batch
            break

    if not next_batch:
        print("All sprint issue batches have already been published.")
        return False

    batch_id = next_batch["batch_id"]
    days = next_batch["days"]
    print(f"Publishing Batch {batch_id} ({days})...")

    published_urls = []
    for issue in next_batch.get("issues", []):
        cmd = [
            "gh",
            "issue",
            "create",
            "--title",
            issue["title"],
            "--assignee",
            issue["assignee"],
            "--body",
            issue["body"],
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            url = result.stdout.strip()
            print(f"Successfully published: {issue['title']} -> {url}")
            published_urls.append(url)
            # Immediately notify the assignee via issue comment
            notify_assignee(url, issue)
        else:
            print(f"Failed to publish {issue['title']}: {result.stderr}", file=sys.stderr)

    next_batch["status"] = "published"
    next_batch["published_urls"] = published_urls
    schedule["current_batch_index"] = batch_id
    save_schedule(schedule)
    print(f"Batch {batch_id} marked as published in sprint_schedule.json.")
    return True


if __name__ == "__main__":
    publish_next_batch()
