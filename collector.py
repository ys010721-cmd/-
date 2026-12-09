import os
import json
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
import requests
from bs4 import BeautifulSoup
from google import genai

# 1. 제미나이 API 키 설정 (GitHub Secrets에 등록하여 안전하게 사용)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

def fetch_google_trends():
    """구글 트렌드 한국 실시간 급상승 RSS 수집"""
    items = []
    try:
        url = "https://trends.google.co.kr/trending/rss?geo=KR"
        res = requests.get(url, headers=HEADERS, timeout=10)
        root = ET.fromstring(res.content)
        for idx, item in enumerate(root.findall(".//item")[:10], 1):
            title = item.find("title").text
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
    """주요 커뮤니티 인기글 제목 및 실제 본문 URL 수집"""
    collected = []

    # ① 디시인사이드 실시간 베스트
    try:
        res = requests.get("https://gall.dcinside.com/board/lists/?id=dcbest", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for idx, row in enumerate(soup.select("tr.ub-content")[:12], 1):
            title_el = row.select_one("td.gall_tit a")
            if title_el and title_el.get("href"):
                href = title_el["href"]
                full_url = href if href.startswith("http") else f"https://gall.dcinside.com{href}"
                collected.append({
                    "site": "dc",
                    "rank": idx,
                    "title": title_el.get_text(strip=True),
                    "url": full_url,
                    "meta": f"실베 {idx}위"
                })
    except Exception as e:
        print(f"[디시 수집 오류] {e}")

    # ② 에펨코리아 포텐 터진 게시판
    try:
        res = requests.get("https://www.fmkorea.com/best", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for idx, li in enumerate(soup.select("li.li_best2_pop0, div.li")[:12], 1):
            title_el = li.select_one("h3.title a, a.hotdeal_var8")
            if title_el and title_el.get("href"):
                href = title_el["href"]
                full_url = href if href.startswith("http") else f"https://www.fmkorea.com{href}"
                collected.append({
                    "site": "fm",
                    "rank": idx,
                    "title": title_el.get_text(strip=True),
                    "url": full_url,
                    "meta": f"포텐 {idx}위"
                })
    except Exception as e:
        print(f"[펨코 수집 오류] {e}")

    # ③ 더쿠 핫게
    try:
        res = requests.get("https://theqoo.net/hot", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for idx, tr in enumerate(soup.select("table.bd_lst tbody tr")[:12], 1):
            if "notice" in tr.get("class", []):
                continue
            title_el = tr.select_one("td.title a")
            if title_el and title_el.get("href"):
                href = title_el["href"]
                full_url = href if href.startswith("http") else f"https://theqoo.net{href}"
                collected.append({
                    "site": "theqoo",
                    "rank": idx,
                    "title": title_el.get_text(strip=True),
                    "url": full_url,
                    "meta": f"핫게 {idx}위"
                })
    except Exception as e:
        print(f"[더쿠 수집 오류] {e}")

    # ④ 네이트판 톡커들의 선택
    try:
        res = requests.get("https://pann.nate.com/talk/ranking", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for idx, li in enumerate(soup.select("ul.post_list li")[:12], 1):
            title_el = li.select_one("dl dt a")
            if title_el and title_el.get("href"):
                href = title_el["href"]
                full_url = href if href.startswith("http") else f"https://pann.nate.com{href}"
                collected.append({
                    "site": "pann",
                    "rank": idx,
                    "title": title_el.get_text(strip=True),
                    "url": full_url,
                    "meta": f"판 랭킹 {idx}위"
                })
    except Exception as e:
        print(f"[네이트판 수집 오류] {e}")

    # ⑤ 뽐뿌 핫게시판
    try:
        res = requests.get("https://www.ppomppu.co.kr/hot.php", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for idx, tr in enumerate(soup.select("tr.line")[:12], 1):
            title_el = tr.select_one("a.title")
            if title_el and title_el.get("href"):
                href = title_el["href"]
                full_url = href if href.startswith("http") else f"https://www.ppomppu.co.kr{href}"
                collected.append({
                    "site": "ppomppu",
                    "rank": idx,
                    "title": title_el.get_text(strip=True),
                    "url": full_url,
                    "meta": f"핫게시판 {idx}위"
                })
    except Exception as e:
        print(f"[뽐뿌 수집 오류] {e}")

    return collected

def analyze_trends_with_ai(raw_items):
    """수집된 게시글 목록을 AI로 클러스터링하여 핵심 키워드 순위 및 대표 게시글 URL 매칭"""
    prompt = f"""
다음은 현재 한국 주요 포털과 커뮤니티에서 실시간으로 수집된 인기글 목록입니다.
서로 같은 사건이나 주제를 다루는 글들을 하나로 묶어서, 지금 가장 화제가 되는 핵심 키워드 TOP 12를 추출하세요.

[규칙]
1. keyword는 2~10자 내외의 직관적인 핵심 단어/이슈명으로 작성할 것.
2. 여러 사이트에서 동시에 등장할수록 상위 순위로 배치하고 score(100~300 사이 정수)를 높게 부여할 것.
3. 각 키워드별로 해당 주제를 가장 잘 보여주는 각 사이트의 '실제 인기글 1개씩'을 posts 배열에 매칭하고, 반드시 입력 데이터에 있는 실제 'url'을 그대로 유지할 것.
4. 반드시 아래 JSON 배열 스키마로만 응답할 것 (마크다운 코드블록 없이 순수 JSON만 출력).

[출력 JSON 예시]
[
  {{
    "id": 1,
    "keyword": "핵심키워드",
    "category": "스포츠/연예/시사/경제/라이프 중 택1",
    "status": "hot",
    "scores": {{ "google": 95, "dc": 92, "fm": 98 }},
    "badges": [
      {{ "site": "fm", "label": "포텐 1위", "url": "입력데이터의_실제_url" }}
    ],
    "posts": [
      {{ "site": "fm", "board": "포텐 터진 게시판", "title": "실제 수집된 글 제목", "meta": "포텐 1위", "url": "입력데이터의_실제_url" }}
    ]
  }}
]

[수집 데이터]
{json.dumps(raw_items, ensure_ascii=False)}
"""
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(text)

if __name__ == "__main__":
    print("1. 데이터 수집 시작...")
    raw_data = fetch_google_trends() + fetch_community_posts()
    print(f"총 {len(raw_data)}개 항목 수집 완료")

    if raw_data:
        print("2. AI 키워드 분석 및 대표 URL 매칭 중...")
        trends_result = analyze_trends_with_ai(raw_data)
        output = {
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trends": trends_result
        }
        with open("trends.json", "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        print("3. trends.json 저장 완료!")
