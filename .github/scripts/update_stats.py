"""Add up the figures shown at the top of the profile from the repositories themselves.

Stars, release downloads, open-source apps and followers are read from the GitHub API
and written between the stats markers in README.md. Nothing is written when the
numbers have not changed. Run with --dry-run to print the block without writing.
"""
import base64
import json
import os
import re
import sys
import urllib.request

OWNER = "Hash-7777"
PROFILE_REPO = "Hash-7777"
API = "https://api.github.com"
TOKEN = os.environ["GITHUB_TOKEN"]


def call(path, method="GET", body=None):
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "profile-figures")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def pages(path):
    out, page = [], 1
    sep = "&" if "?" in path else "?"
    while True:
        chunk = call(f"{path}{sep}per_page=100&page={page}")
        out += chunk
        if len(chunk) < 100:
            return out
        page += 1


def figures():
    repos = [r for r in pages(f"/users/{OWNER}/repos?type=owner") if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in repos)
    downloads = apps = 0
    for r in repos:
        if r["name"] == PROFILE_REPO:
            continue
        releases = [x for x in pages(f"/repos/{OWNER}/{r['name']}/releases") if not x["draft"]]
        if releases:
            apps += 1
            downloads += sum(a["download_count"] for x in releases for a in x["assets"])
    followers = call(f"/users/{OWNER}")["followers"]
    return stars, downloads, apps, followers


def block(stars, downloads, apps, followers):
    n = lambda v: f"{v:,}"
    return (
        "<!-- stats:start -->\n"
        f"| **{n(stars)}** | **{n(downloads)}** | **{apps}** | **{n(followers)}** |\n"
        "|:--:|:--:|:--:|:--:|\n"
        "| <sub>stars earned</sub> | <sub>app downloads</sub> | <sub>open-source apps</sub> | <sub>followers</sub> |\n"
        "<!-- stats:end -->"
    )


def main():
    dry = "--dry-run" in sys.argv
    stars, downloads, apps, followers = figures()
    new_block = block(stars, downloads, apps, followers)
    if dry and "--local" in sys.argv:
        text = open("README.md", encoding="utf-8").read()
        sha = None
    else:
        meta = call(f"/repos/{OWNER}/{PROFILE_REPO}/contents/README.md")
        text = base64.b64decode(meta["content"]).decode("utf-8")
        sha = meta["sha"]
    pattern = re.compile(r"<!-- stats:start -->.*?<!-- stats:end -->", re.S)
    if not pattern.search(text):
        sys.exit("stats markers not found in README.md")
    updated = pattern.sub(lambda _: new_block, text)
    print(new_block)
    if updated == text:
        print("figures unchanged, nothing to write")
        return
    if dry:
        print("dry run, not writing")
        return
    message = (
        "Update the profile figures from the repositories\n\n"
        f"Developer: {os.environ.get('DEVELOPER_NAME', 'Seif Hashish')}\n"
        f"Project: {PROFILE_REPO}\n\n"
        "Summary:\n"
        f"- Stars {stars:,}, release downloads {downloads:,}, open-source apps {apps}, followers {followers:,}.\n\n"
        "Verification:\n"
        "- Counted from the GitHub API across every public repository that is not a fork.\n"
    )
    call(
        f"/repos/{OWNER}/{PROFILE_REPO}/contents/README.md",
        method="PUT",
        body={
            "message": message,
            "content": base64.b64encode(updated.encode("utf-8")).decode(),
            "sha": sha,
        },
    )
    print("README.md updated")


if __name__ == "__main__":
    main()
