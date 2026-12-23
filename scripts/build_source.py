#!/usr/bin/env python3
"""根据 apps-config.json 构建 AltStore / LiveContainer 源 (apps.json)。

流程：
1. 读取 apps-config.json 中每个应用的 GitHub 上游仓库与资产匹配规则；
2. 调用 GitHub Releases API 获取最新正式版，匹配到 IPA 资产；
3. 若 ipas/ 下尚无该文件则下载；
4. 从 IPA 的 Info.plist 读取 bundleIdentifier / 版本 / 最低系统版本，并提取应用图标；
5. 生成 apps.json（下载地址指向本仓库 raw 链接），可被 LiveContainer / AltStore / SideStore 识别。
"""
import argparse
import json
import os
import plistlib
import re
import sys
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IPA_DIR = os.path.join(ROOT, "ipas")
ICON_DIR = os.path.join(ROOT, "icons")
CONFIG = os.path.join(ROOT, "apps-config.json")
OUTPUT = os.path.join(ROOT, "apps.json")

API = "https://api.github.com"


def http_get(url, headers=None, retries=3):
    headers = headers or {}
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == retries - 1:
                raise
            print(f"  重试 {i + 1}/{retries}: {e}", file=sys.stderr)
            time.sleep(2)


def gh_headers(token):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "ipa-source-builder"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def latest_release(repo, token):
    """返回仓库最新的正式版 Release（没有正式版时退回最新 Release）。"""
    url = f"{API}/repos/{repo}/releases?per_page=20"
    releases = json.loads(http_get(url, gh_headers(token)))
    if isinstance(releases, dict):
        raise RuntimeError(f"GitHub API 返回异常: {releases.get('message')}")
    for r in releases:
        if not r.get("draft") and not r.get("prerelease"):
            return r
    return releases[0] if releases else None


def download(url, dest, token=None):
    tmp = dest + ".part"
    print(f"  下载 {url}")
    data = http_get(url, {"User-Agent": "ipa-source-builder", **({"Authorization": f"Bearer {token}"} if token else {})})
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)


def inspect_ipa(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        info_names = [n for n in names if re.match(r"^Payload/[^/]+\.app/Info\.plist$", n)]
        if not info_names:
            raise RuntimeError(f"{path} 不是有效的 IPA")
        info = plistlib.loads(z.read(info_names[0]))
        app_dir = info_names[0].rsplit("/", 1)[0]
        # 优先选择 180px 或 120px 的 AppIcon PNG，其次任意 AppIcon PNG
        icons = [n for n in names if n.startswith(app_dir + "/") and "AppIcon" in n and n.lower().endswith(".png")]
        icons.sort(key=lambda n: (0 if "@3x" in n and "60x60" in n else 1 if "60x60" in n else 2, len(n)))
        icon_bytes = z.read(icons[0]) if icons else None
    return {
        "bundleIdentifier": info.get("CFBundleIdentifier"),
        "version": info.get("CFBundleShortVersionString"),
        "buildVersion": info.get("CFBundleVersion"),
        "minOSVersion": info.get("MinimumOSVersion"),
        "icon": icon_bytes,
    }


def ensure_source_icon(path):
    """源自身的图标：不存在时用 Pillow 生成一个简单图标。"""
    if os.path.exists(path):
        return
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("  未安装 Pillow，跳过生成源图标", file=sys.stderr)
        return
    img = Image.new("RGBA", (1024, 1024), (59, 111, 224, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([140, 140, 884, 884], radius=170, fill=(255, 255, 255, 38))
    d.rounded_rectangle([290, 520, 734, 760], radius=40, outline=(255, 255, 255, 255), width=52)
    d.line([(512, 230), (512, 560)], fill=(255, 255, 255, 255), width=64)
    d.polygon([(512, 660), (356, 500), (668, 500)], fill=(255, 255, 255, 255))
    img.resize((256, 256), Image.LANCZOS).save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), help="owner/repo，用于生成 raw 下载链接")
    ap.add_argument("--base-url", default="", help="下载链接前缀，默认 https://raw.githubusercontent.com/<repo>/main/ipas")
    args = ap.parse_args()

    if not args.repo:
        print("缺少 --repo owner/repo", file=sys.stderr)
        sys.exit(1)
    base_url = args.base_url or f"https://raw.githubusercontent.com/{args.repo}/main/ipas"
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    os.makedirs(IPA_DIR, exist_ok=True)
    os.makedirs(ICON_DIR, exist_ok=True)
    ensure_source_icon(os.path.join(ICON_DIR, "source.png"))

    config = json.load(open(CONFIG, encoding="utf-8"))
    apps = []

    for app in config:
        icon_base = base_url.rsplit("/", 1)[0] + "/icons"

        # 情况 A：没有公开 GitHub 上游的手动 IPA，直接读取 ipas/ 下指定文件
        if not app.get("repo"):
            local_path = os.path.join(IPA_DIR, app["file"])
            if not os.path.exists(local_path):
                print(f"== {app['name']}：缺少 {app['file']}，跳过", file=sys.stderr)
                continue
            meta = inspect_ipa(local_path)
            icon_rel = None
            if meta["icon"]:
                icon_rel = f"icons/{app['slug']}.png"
                with open(os.path.join(ROOT, icon_rel), "wb") as f:
                    f.write(meta["icon"])
            apps.append({
                "name": app["name"],
                "bundleIdentifier": meta["bundleIdentifier"],
                "developerName": app["developerName"],
                "subtitle": app["subtitle"],
                "localizedDescription": app.get("versionNotes") or app["localizedDescription"],
                "iconURL": f"{icon_base}/{app['slug']}.png",
                "tintColor": app["tintColor"],
                "category": app["category"],
                "versions": [{
                    "version": meta["version"],
                    "date": app.get("releaseDate") or "2026-01-01T00:00:00Z",
                    "localizedDescription": app.get("versionNotes") or app["subtitle"],
                    "downloadURL": f"{base_url}/{app['file']}",
                    "size": os.path.getsize(local_path),
                    "minOSVersion": meta["minOSVersion"] or "15.0",
                }],
            })
            print(f"== {app['name']}（手动包）：{meta['version']} ({meta['bundleIdentifier']})")
            continue

        print(f"== {app['name']} ({app['repo']})")
        release = latest_release(app["repo"], token)
        if not release:
            print("  跳过：没有可用 Release", file=sys.stderr)
            continue
        pattern = re.compile(app["assetPattern"])
        asset = next((a for a in release.get("assets", []) if pattern.search(a["name"])), None)
        if not asset:
            print(f"  跳过：Release {release['tag_name']} 中没有匹配 {app['assetPattern']} 的资产", file=sys.stderr)
            continue

        filename = f"{app['slug']}-{release['tag_name'].lstrip('v')}.ipa"
        # 清理旧版本文件
        for old in os.listdir(IPA_DIR):
            if old.startswith(app["slug"] + "-") and old.endswith(".ipa") and old != filename:
                os.remove(os.path.join(IPA_DIR, old))
                print(f"  删除旧版本 {old}")
        local_path = os.path.join(IPA_DIR, filename)
        need_download = not os.path.exists(local_path) or os.path.getsize(local_path) != asset["size"]
        if need_download:
            if os.path.exists(local_path):
                os.remove(local_path)
            download(asset["browser_download_url"], local_path, token)
        else:
            print(f"  已存在 {filename}")
        # 若上游资产大小对不上（如被截断），重新下载一次
        if os.path.getsize(local_path) != asset["size"]:
            os.remove(local_path)
            download(asset["browser_download_url"], local_path, token)

        meta = inspect_ipa(local_path)
        if meta["bundleIdentifier"] != app.get("bundleIdentifier", meta["bundleIdentifier"]):
            print(f"  警告：bundleIdentifier 与配置不一致: {meta['bundleIdentifier']}")

        icon_rel = None
        if meta["icon"]:
            icon_rel = f"icons/{app['slug']}.png"
            with open(os.path.join(ROOT, icon_rel), "wb") as f:
                f.write(meta["icon"])

        notes = (release.get("body") or "").strip()
        notes = re.sub(r"\r\n?", "\n", notes)
        notes = notes[:4000] + ("…" if len(notes) > 4000 else "")

        icon_base = base_url.rsplit("/", 1)[0] + "/icons"
        apps.append({
            "name": app["name"],
            "bundleIdentifier": meta["bundleIdentifier"],
            "developerName": app["developerName"],
            "subtitle": app["subtitle"],
            "localizedDescription": app["localizedDescription"],
            "iconURL": f"{icon_base}/{app['slug']}.png",
            "tintColor": app["tintColor"],
            "category": app["category"],
            "versions": [{
                "version": meta["version"],
                "date": release.get("published_at", ""),
                "localizedDescription": notes or app["subtitle"],
                "downloadURL": f"{base_url}/{filename}",
                "size": os.path.getsize(local_path),
                "minOSVersion": meta["minOSVersion"] or "15.0",
            }],
        })
        print(f"  完成 {app['name']} {meta['version']} ({meta['bundleIdentifier']}) {os.path.getsize(local_path)} bytes")

    source = {
        "name": "My IPA Source",
        "identifier": "local.ipa.source",
        "subtitle": "个人自用软件源",
        "description": "由 GitHub Actions 自动同步上游开源项目 Release 的个人 LiveContainer / AltStore 软件源。",
        "iconURL": f"{base_url.rsplit('/', 1)[0]}/icons/source.png",
        "website": f"https://github.com/{args.repo}",
        "tintColor": "#3B6FE0",
        "featuredApps": [a["bundleIdentifier"] for a in apps],
        "apps": apps,
    }
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(source, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"写入 {OUTPUT}，共 {len(apps)} 个应用")


if __name__ == "__main__":
    main()
