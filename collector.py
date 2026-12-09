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
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

def fetch_google_trends():
    items = []
    try:
        url = "https://trends.google.co.kr/trending/rss?geo=KR"
        res = requests.get(url, headers=HEADERS, timeout=10)
        res.raise_for_status()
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
        print(f"[Google 수집 오류] {e}")
    return items

def fetch_community_posts():
    collected = []

    sources = [
        ("dc", "https://gall.dcinside.com/board/lists/?id=dcbest", "tr.ub-content", "td.gall_tit a", "https://gall.dcinside.com", "실베"),
        ("fm", "https://www.fmkorea.com/best", "li.li_best2_pop0, div.li", "h3.title a, a.hotdeal_var8", "https://www.fmkorea.com", "포텐"),
        ("theqoo", "https://theqoo.net/hot", "table.bd_lst tbody tr", "td.title a", "https://theqoo.net", "핫게"),
        ("pann", "https://pann.nate.com/talk/ranking", "ul.post_list li", "dl dt a", "https://pann.nate.com", "판 랭킹"),
        ("ppomppu", "https://www.ppomppu.co.kr/hot.php", "tr.line", "a.title", "https://www.ppomppu.co.kr", "핫게시판"),
    ]

    for site_key, url, row_sel, link_sel, base_url, label in sources:
        try:
            res = requests.get(url, headers=HEADERS, timeout=10)
            res.raise_for_status()
            soup = BeautifulSoup(res.text, "html.parser")
            count = 0
            for row in soup.select(row_sel):
                if "notice" in row.get("class", []):
                    continue
                a_el = row.select_one(link_sel)
                if a_el and a_el.get("href"):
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
                        "title": a_el.get_text(" ", strip=True),
                        "url": full_url,
                        "meta": f"{label} {count}위"
                    })
                    if count >= 10:
                        break
            print(f"[{site_key}] {count}건 수집")
        except Exception as e:
            print(f"[{site_key} 수집 오류] {e}")

    return collected

def build_fallback_trends(raw_items):
    """AI 호출 실패 시에도 기본 순위 데이터를 만들어 워크플로우가 깨지지 않게 함"""
    trends = []
    for idx, item in enumerate(raw_items[:12], 1):
        short_kw = item["title"][:12]
        trends.append({
            "id": idx,
            "keyword": short_kw,
            "category": "이슈",
            "status": "hot",
            "scores": {item["site"]: max(50, 100 - idx * 4)},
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
        print("GEMINI_API_KEY가 없어 기본 모드로 저장합니다.")
        return build_fallback_trends(raw_items)

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""
다음은 한국 주요 포털과 커뮤니티에서 실시간으로 수집된 인기글 목록입니다.
비슷한 주제나 키워드끼리 묶어 화제성 순위 TOP 12를 만들어 주세요.

반드시 순수 JSON 배열만 출력하세요(코드블록 ``` 없이).
각 원소 형식:
{{
  "id": 1,
  "keyword": "핵심키워드",
  "category": "스포츠/연예/시사/경제/라이프 중 하나",
  "status": "hot",
  "scores": {{ "google": 90 }},
  "badges": [{{ "site": "google", "label": "구글 실시간 1위", "url": "입력데이터의_실제_url" }}],
  "posts": [{{ "site": "google", "board": "실시간 검색", "title": "실제_제목", "meta": "구글 실시간 1위", "url": "입력데이터의_실제_url" }}]
}}

수집 데이터:
{json.dumps(raw_items[:60], ensure_ascii=False)}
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
    raw_data = fetch_google_trends() + fetch_community_posts()
    print(f"총 수집 건수: {len(raw_data)}")
    trends_result = analyze_trends_with_ai(raw_data)
    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trends": trends_result
    }
    with open("trends.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("trends.json 저장 완료")
