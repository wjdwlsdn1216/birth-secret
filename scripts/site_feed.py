"""다시 올 때를 알려 주는 두 파일: feed.xml(주마다 달라진 형제, RSS 2.0)과 week.ics(매주 월요일 알림, iCalendar)."""
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.parse import quote

from site_core import BASE, NAME, OUT, SITE_URL, e, load


def link(path):
    """모아 보는 앱이 열 수 있는 온전한 주소. 배포 주소를 모르면 이 컴퓨터의 시험 주소를 쓴다."""
    return f"{SITE_URL or 'http://127.0.0.1:8765' + BASE}/{quote(path, safe='/#')}"


def both(slug):
    p, m = load()["pairs"][slug], load()["members"]
    return f'{m[p["a"]]["name"]} × {m[p["b"]]["name"]}'


def story(w):
    """그 주의 소식 한 편. 수는 모두 weekly 표에서 온다."""
    lines = [f"{both(x['slug'])}: 함께 권한 답 {x['n']}편" for x in w["pairs"]]
    lines += [f"새로 함께 나옴: {both(s)}" for s in w["first"]] + [f"다시 함께 나옴: {both(s)}" for s in w["again"]] + [f"빠짐: {both(s)}" for s in w["left"]]
    lines += [f"편수가 달라짐: {both(x['slug'])} {x['was']}편에서 {x['now']}편" for x in w["moves"]]
    return lines + ["출처: GenRank.com"]


def feed():
    d, items = load(), []
    for w in d["weekly"]:
        at = link(f"week/#w-{w['week']}")
        day = datetime.fromisoformat(w["week"]).replace(tzinfo=timezone.utc)
        items.append(f"<item><title>{w['week']} 측정 주: 함께 권한 형제 {w['count']}쌍, 달라진 쌍 {w['changed']}쌍</title><link>{e(at)}</link><guid isPermaLink=\"false\">birth-secret-{w['week']}</guid><pubDate>{format_datetime(day)}</pubDate><description>{e('<br>'.join(e(x) for x in story(w)))}</description></item>")
    body = "\n".join(items)
    (OUT / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{NAME}: 주마다 달라진 형제</title><link>{e(link("week/"))}</link><description>AI가 한 답에서 함께 권한 형제를 측정 주마다 세어 앞 주와 견줍니다. 출처: GenRank.com</description><language>ko</language>\n{body}\n</channel></rss>\n', encoding="utf-8", newline="\n")


def fold(line):
    """iCalendar는 한 줄이 75바이트를 넘으면 접어야 한다. 한글 가운데를 자르지 않는다."""
    out, now = [], ""
    for c in line:
        if len((now + c).encode()) > 73:
            out.append(now)
            now = " "
        now += c
    return "\r\n".join(out + [now])


def calendar():
    d = load()
    start = datetime.fromisoformat(d["next"]["update"]).replace(hour=3)  # 월요일 정오(한국). 새 자료가 그때 있다고 약속하지는 않는다
    stamp = lambda t: t.strftime("%Y%m%dT%H%M%SZ")
    rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//birth-secret//week//KO", "BEGIN:VEVENT", "UID:birth-secret-week@wjdwlsdn1216.github.io",
            f"DTSTAMP:{stamp(datetime.fromisoformat(d['latest_week']))}", f"DTSTART:{stamp(start)}", f"DTEND:{stamp(start + timedelta(minutes=10))}", "RRULE:FREQ=WEEKLY;BYDAY=MO",
            "SUMMARY:AI가 함께 권한 형제 보기 (출생의 비밀)", "DESCRIPTION:새 답을 받은 주에는 이번 주의 형제와 달라진 쌍이 새로 나옵니다. 장 볼 것이 있으면 수첩에 지난 값도 있습니다.", f"URL:{link('#week')}", "END:VEVENT", "END:VCALENDAR"]
    (OUT / "week.ics").write_bytes(("\r\n".join(fold(x) for x in rows) + "\r\n").encode())
