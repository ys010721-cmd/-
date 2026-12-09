import os
import json
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests
from bs4 import BeautifulSoup
from google import genai

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.google.com/"
}

def fetch_google_trends():
    items = []
    try:
        url = "https://trends.google.co.kr/trending/rss?geo=KR"
        res = requests.get(url, headers=HEADERS, timeout=10)
        root = ET.fromstring(res.content)
        for idx, item in enumerate(root.findall(".//item")[:10], 1):
            title_el = item.find("title")
            if title_el is not None and title_el.text:
                title = title_el.text.strip()
                items.append({
                    "site": "google",
                    "rank": idx,
                    "title": title,
                    "url": f"https://www.google.com/search?q={urllib.parse.quote(title)}",
                    "meta": f"구글 실시간 {idx}위"
                })
    except Exception as e:
        print(f"[Google 오류] {e}")
    return items

def fetch_naver_news():
    """네이버 주요 뉴스 랭킹/속보 RSS 수집"""
    items = []
    try:
        # 구글 뉴스 KR(네이버/주요 언론사) + 네이버 인기 이슈 대체 피드
        url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
        res = requests.get(url, headers=HEADERS, timeout=10)
        root = ET.fromstring(res.content)
        for idx, item in enumerate(root.findall(".//item")[:10], 1):
            title_el = item.find("title")
            link_el = item.find("link")
            if title_el is not None and title_el.text:
                clean_title = title_el.text.rsplit(" - ", 1)[0].strip()
                items.append({
                    "site": "naver",
                    "rank": idx,
                    "title": clean_title,
                    "url": link_el.text.strip() if link_el is not None else f"https://search.naver.com/search.naver?query={urllib.parse.quote(clean_title)}",
                    "meta": f"네이버·뉴스 {idx}위"
                })
    except Exception as e:
        print(f"[Naver 오류] {e}")
    return items

def fetch_x_trends():
    """한국 X(트위터) 실시간 트렌드 공개 미러 수집"""
    items = []
    try:
        res = requests.get("https://trends24.in/korea/", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for idx, a_el in enumerate(soup.select("ol.trend-card__list li a")[:10], 1):
            kw = a_el.get_text(strip=True)
            if kw:
                items.append({
                    "site": "x",
                    "rank": idx,
                    "title": kw,
                    "url": f"https://x.com/search?q={urllib.parse.quote(kw)}",
                    "meta": f"X 트렌드 {idx}위"
                })
    except Exception as e:
        print(f"[X 오류] {e}")
    return items

def fetch_community_posts():
    """모바일/RSS 경로를 활용한 커뮤니티 인기글 수집"""
    collected = []

    sources = [
        # 디시인사이드 모바일 실베
        ("dc", "https://m.dcinside.com/board/dcbest", "ul.gall-detail-lst li", "a.lt", "https://m.dcinside.com", "실베"),
        # 에펨코리아 포텐
        ("fm", "https://m.fmkorea.com/best", "li.li_best2_pop0, div.li", "h3.title a, a.hotdeal_var8", "https://m.fmkorea.com", "포텐"),
        # 더쿠 핫게
        ("theqoo", "https://theqoo.net/hot", "table.bd_lst tbody tr", "td.title a", "https://theqoo.net", "핫게"),
        # 네이트판 톡커들의 선택
        ("pann", "https://m.pann.nate.com/talk/ranking", "ul.list li", "a", "https://m.pann.nate.com", "판 랭킹"),
        # 인스티즈 이슈
        ("instiz", "https://www.instiz.net/pt?srt=3", "table#mainboard tr", "td.listsubject a", "https://www.instiz.net", "인기이슈"),
        # 뽐뿌 핫게시판 RSS
        ("ppomppu", "https://www.ppomppu.co.kr/rss.php?id=ppomppu", "item", "title", "https://www.ppomppu.co.kr", "뽐뿌게시판"),
    ]

    for site_key, url, row_sel, link_sel, base_url, label in sources:
        try:
            res = requests.get(url, headers=HEADERS, timeout=10)
            if "rss.php" in url:
                root = ET.fromstring(res.content)
                for idx, item in enumerate(root.findall(".//item")[:8], 1):
                    t = item.find("title")
                    l = item.find("link")
                    if t is not None and t.text:
                        collected.append({
                            "site": site_key,
                            "rank": idx,
                            "title": t.text.strip(),
                            "url": l.text.strip() if l is not None else url,
                            "meta": f"{label} {idx}위"
                        })
                print(f"[{site_key}] RSS 수집 완료")
                continue

            soup = BeautifulSoup(res.text, "html.parser")
            count = 0
            for row in soup.select(row_sel):
                if "notice" in row.get("class", []):
                    continue
                a_el = row.select_one(link_sel)
                if a_el and a_el.get("href"):
                    title_txt = a_el.get_text(" ", strip=True)
                    if len(title_txt) < 2:
                        continue
                    count += 1
                    href = a_el["href"].strip()
                    if href.startswith("http"):
                        full_url = href
                    elif href.startswith("/"):
                        full_url = f"{base_url}{href}"
                    else:
                        full_url = f"{base_url}/{href}"
                    collected.append({
                        "site": site_key,
                        "rank": count,
                        "title": title_txt,
                        "url": full_url,
                        "meta": f"{label} {count}위"
                    })
                    if count >= 8:
                        break
            print(f"[{site_key}] {count}건 수집")
        except Exception as e:
            print(f"[{site_key} 오류] {e}")

    return collected

def build_fallback_trends(raw_items):
    trends = []
    for idx, item in enumerate(raw_items[:15], 1):
        trends.append({
            "id": idx,
            "keyword": item["title"][:14],
            "category": "실시간",
            "status": "hot",
            "scores": {item["site"]: max(50, 100 - idx * 3)},
            "badges": [{"site": item["site"], "label": item["meta"], "url": item["url"]}],
            "posts": [{
                "site": item["site"],
                "board": item["meta"],
                "title": item["title"],
                "meta": item["meta"],
                "url": item["url"]
            }]
        })
    return trends

def analyze_trends_with_ai(raw_items):
    if not GEMINI_API_KEY:
        return build_fallback_trends(raw_items)

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""
다음은 한국 9개 주요 포털·SNS·커뮤니티(구글, 네이버, X, 디시, 펨코, 더쿠, 네이트판, 인스티즈, 뽐뿌)에서 수집된 실시간 인기 항목입니다.
여러 사이트에서 공통으로 언급되거나 화제성이 높은 주제끼리 묶어 핵심 키워드 TOP 15를 뽑아주세요.

[중요 규칙]
1. 반드시 순수 JSON 배열만 출력하세요(마크다운 ``` 없이).
2. 특정 한 사이트만 편중되지 말고, 수집된 여러 사이트의 항목들을 골고루 반영하세요.
3. badges와 posts의 url은 반드시 입력 데이터에 있는 실제 url을 그대로 사용하세요.

[JSON 형식]
[
  {{
    "id": 1,
    "keyword": "핵심키워드",
    "category": "스포츠/연예/시사/경제/라이프 중 택1",
    "status": "hot",
    "scores": {{ "google": 90, "naver": 85, "x": 80 }},
    "badges": [{{ "site": "naver", "label": "네이버·뉴스 1위", "url": "실제_url" }}],
    "posts": [{{ "site": "naver", "board": "주요 뉴스", "title": "실제_제목", "meta": "네이버·뉴스 1위", "url": "실제_url" }}]
  }}
]

[수집 데이터]
{json.dumps(raw_items[:80], ensure_ascii=False)}
"""
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = (response.text or "").strip()
        if text.startswith("```"):
            parts = text.split("\n", 1)
            text = parts[1] if len(parts) > 1 else text
            if "```" in text:
                text = text.rsplit("```", 1)[0].strip()
        parsed = json.loads(text)
        if isinstance(parsed, list) and len(parsed) > 0:
            return parsed
    except Exception as e:
        print(f"[AI 분석 오류 -> 기본 모드 대체] {e}")

    return build_fallback_trends(raw_items)

if __name__ == "__main__":
    raw_data = fetch_google_trends() + fetch_naver_news() + fetch_x_trends() + fetch_community_posts()
    print(f"총 수집 건수: {len(raw_data)}")
    trends_result = analyze_trends_with_ai(raw_data)
    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trends": trends_result
    }
    with open("trends.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("trends.json 저장 완료")
