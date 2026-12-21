import re
from urllib.parse import urlparse

PLATFORMS = {
    "youtube.com":       {"name": "YouTube",         "icon": "youtube",   "color": "#FF0000", "category": "video"},
    "youtu.be":          {"name": "YouTube",         "icon": "youtube",   "color": "#FF0000", "category": "video"},
    "youtube.com/shorts":{"name": "YouTube Shorts",  "icon": "youtube",   "color": "#FF0000", "category": "video"},
    "instagram.com":     {"name": "Instagram",       "icon": "instagram", "color": "#E4405F", "category": "social"},
    "tiktok.com":        {"name": "TikTok",          "icon": "tiktok",    "color": "#000000", "category": "social"},
    "x.com":             {"name": "X (Twitter)",     "icon": "x",         "color": "#1DA1F2", "category": "social"},
    "twitter.com":       {"name": "X (Twitter)",     "icon": "x",         "color": "#1DA1F2", "category": "social"},
    "facebook.com":      {"name": "Facebook",        "icon": "facebook",  "color": "#1877F2", "category": "social"},
    "fb.com":            {"name": "Facebook",        "icon": "facebook",  "color": "#1877F2", "category": "social"},
    "reddit.com":        {"name": "Reddit",          "icon": "reddit",    "color": "#FF4500", "category": "social"},
    "soundcloud.com":    {"name": "SoundCloud",      "icon": "soundcloud","color": "#FF5500", "category": "audio"},
    "spotify.com":       {"name": "Spotify",         "icon": "spotify",   "color": "#1DB954", "category": "audio"},
    "twitch.tv":         {"name": "Twitch",          "icon": "twitch",    "color": "#9146FF", "category": "streaming"},
    "vimeo.com":         {"name": "Vimeo",           "icon": "vimeo",     "color": "#1AB7EA", "category": "video"},
    "dailymotion.com":   {"name": "Dailymotion",     "icon": "dailymotion","color":"#0066DC", "category": "video"},
    "rumble.com":        {"name": "Rumble",          "icon": "rumble",    "color": "#85C742", "category": "video"},
    "pinterest.com":     {"name": "Pinterest",       "icon": "pinterest", "color": "#BD081C", "category": "social"},
    "tumblr.com":        {"name": "Tumblr",          "icon": "tumblr",    "color": "#36465D", "category": "social"},
    "flickr.com":        {"name": "Flickr",          "icon": "flickr",    "color": "#0063DC", "category": "photo"},
    "bandcamp.com":      {"name": "Bandcamp",        "icon": "bandcamp",  "color": "#1DA0C3", "category": "audio"},
    "vimeo.com":         {"name": "Vimeo",           "icon": "vimeo",     "color": "#1AB7EA", "category": "video"},
    "twitch.tv":         {"name": "Twitch",          "icon": "twitch",    "color": "#9146FF", "category": "streaming"},
    "kick.com":          {"name": "Kick",            "icon": "kick",      "color": "#53FC18", "category": "streaming"},
    "odysee.com":        {"name": "Odysee",          "icon": "odysee",    "color": "#0066FF", "category": "video"},
    "bitchute.com":      {"name": "BitChute",        "icon": "bitchute",  "color": "#0066CC", "category": "video"},
    "liveleak.com":      {"name": "LiveLeak",        "icon": "liveleak",  "color": "#00AA00", "category": "video"},
    "dailymotion.com":   {"name": "Dailymotion",     "icon": "dailymotion","color":"#0066DC", "category": "video"},
    "mixcloud.com":      {"name": "Mixcloud",        "icon": "mixcloud",  "color": "#5000FF", "category": "audio"},
    "audiomack.com":     {"name": "Audiomack",       "icon": "audiomack", "color": "#FFA200", "category": "audio"},
    "likee.com":         {"name": "Likee",           "icon": "likee",     "color": "#FF3366", "category": "social"},
    "snapchat.com":      {"name": "Snapchat",        "icon": "snapchat",  "color": "#FFFC00", "category": "social"},
    "loom.com":          {"name": "Loom",            "icon": "loom",      "color": "#625DF5", "category": "video"},
    "streamable.com":    {"name": "Streamable",      "icon": "streamable", "color":"#0B84FF", "category": "video"},
    "imgur.com":         {"name": "Imgur",           "icon": "imgur",     "color": "#1BB76E", "category": "photo"},
    "gyfcat.com":        {"name": "Gfycat",          "icon": "gfycat",    "color": "#FF6633", "category": "video"},
    "redgifs.com":       {"name": "RedGifs",         "icon": "redgifs",   "color": "#FF4444", "category": "video"},
}

BLOCKED_DOMAINS = {
    "vk.com", "m.vk.com", "vkvideo.ru", "vk.ru",
    "ok.ru", "odnoklassniki.ru",
    "rutube.ru",
    "zen.yandex.ru", "dzen.ru",
    "smotrim.ru",
    "sborne.net",
    "vkclip.ru",
    "yandex.ru/video", "yandex.ru", "yandex.net",
    "my.mail.ru", "video.mail.ru",
    "tv.zvezda.ru", "ivi.ru", "start.ru", "premier.ru",
    "more.tv", "wink.rt.ru", "player.ru",
    "sportbox.ru", "matchtv.ru", "vkusvill.ru",
    "ok.ru/video",
}

POPULAR_SERVICES = [
    {"name": "YouTube",       "icon": "youtube",    "color": "#FF0000", "url": "youtube.com"},
    {"name": "YouTube Shorts","icon": "youtube",    "color": "#FF0000", "url": "youtube.com/shorts"},
    {"name": "TikTok",        "icon": "tiktok",     "color": "#000000", "url": "tiktok.com"},
    {"name": "Instagram",     "icon": "instagram",  "color": "#E4405F", "url": "instagram.com"},
    {"name": "X (Twitter)",   "icon": "x",          "color": "#1DA1F2", "url": "x.com"},
    {"name": "Facebook",      "icon": "facebook",   "color": "#1877F2", "url": "facebook.com"},
    {"name": "SoundCloud",    "icon": "soundcloud", "color": "#FF5500", "url": "soundcloud.com"},
    {"name": "Spotify",       "icon": "spotify",    "color": "#1DB954", "url": "spotify.com"},
]

AUDIO_SERVICES = [
    {"name": "SoundCloud",  "icon": "soundcloud", "color": "#FF5500", "desc": "Skachivayte treki i pleilisty"},
    {"name": "Spotify",     "icon": "spotify",    "color": "#1DB954", "desc": "Skachivayte treki, al'bomy, pleilisty"},
    {"name": "Audiomack",   "icon": "audiomack",  "color": "#FFA200", "desc": "Skachivayte muzyku v vysokom kachestve"},
    {"name": "Mixcloud",    "icon": "mixcloud",   "color": "#5000FF", "desc": "Skachivayte miksy i podkasty"},
    {"name": "Bandcamp",    "icon": "bandcamp",   "color": "#1DA0C3", "desc": "Podderzhivayte artistov"},
]


def _parse_url(url: str):
    """Возвращает (host без www., path) или (None, None) при ошибке."""
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
    except Exception:
        return None, None
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host, parsed.path


def detect_platform(url: str) -> dict:
    """Определяет платформу по URL. Возвращает {name, icon, color, category}."""
    host, path = _parse_url(url)
    if host is None:
        return {"name": "Unknown", "icon": "globe", "color": "#888888", "category": "unknown"}

    if "youtube.com" in host or "youtu.be" in host:
        if "/shorts/" in path:
            return {"name": "YouTube Shorts", "icon": "youtube", "color": "#FF0000", "category": "video"}
        return {"name": "YouTube", "icon": "youtube", "color": "#FF0000", "category": "video"}

    for domain, info in PLATFORMS.items():
        if "/" in domain:
            continue
        if host == domain or host.endswith("." + domain):
            return info

    return {"name": host, "icon": "globe", "color": "#888888", "category": "unknown"}


def is_blocked(url: str) -> tuple:
    """Проверяет заблокирована ли платформа. Возвращает (bool, reason)."""
    host, path = _parse_url(url)
    if host is None:
        return False, ""

    full = f"{host}{path}"
    for blocked in BLOCKED_DOMAINS:
        if "/" in blocked:
            if full.startswith(blocked):
                return True, f"Площадка '{blocked}' не поддерживается"
        elif host == blocked or host.endswith("." + blocked):
            return True, f"Площадка '{blocked}' не поддерживается"

    return False, ""


def is_valid_url(url: str) -> bool:
    """Проверяет является ли строка валидной URL-ссылкой."""
    url = url.strip()
    if not url:
        return False
    if re.match(r'^https?://', url, re.IGNORECASE):
        return True
    if re.match(r'^www\.', url, re.IGNORECASE):
        return True
    if re.match(r'^[a-zA-Z0-9][-a-zA-Z0-9]*\.[a-zA-Z]{2,}', url):
        return True
    return False
