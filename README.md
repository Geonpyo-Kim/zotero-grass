# Zotero Grass

> **GitHub-style paper reading contribution graph powered by your Zotero PDF annotations — zero private note leaks, zero build steps, zero hosting cost.**

![Zotero Grass Preview](site/heatmap.svg)

Zotero PDF 뷰어에서 형광펜을 긋고 메모를 남기는 습관을 **독립된 GitHub 스타일 잔디 웹페이지**로 자동 시각화해 주는 오픈소스 템플릿입니다.  
실제 GitHub 코딩 잔디를 억지로 채우지 않고도, 매일 논문을 꾸준히 읽는 연구 활동을 깔끔하게 기록하고 공유할 수 있습니다.

---

## Key Features

- **Privacy-First Sanitizer**: PDF 하이라이트 원문(`annotationText`), 말풍선 메모 본문(`annotationComment`), 일반 노트 내용은 수집 단계에서 **개수와 페이지 수만 센 뒤 즉시 폐기**합니다. 공개 JSON에 개인 메모는 단 한 글자도 저장되지 않습니다.
- **`#private` 논문 마스킹/제외**: `#private` 태그가 붙은 논문은 잔디 활동량은 유지하면서 제목·링크·태그를 `"Private Paper"`로 숨기거나(`mask`), 아예 제외(`exclude`)할 수 있습니다.
- **블로그 리뷰 글 선택적 연동**: 모든 읽은 논문을 블로그에 쓰지 않아도 자연스럽게 동작합니다. 리뷰 글이 있는 논문에는 `📝 리뷰 글 읽기` 버튼이 강조되고, 리뷰가 없는 논문은 원문(arXiv/DOI) 링크와 활동 뱃지가 깔끔하게 표시됩니다.
- **Zero-Dependency & Zero-Cost**: Python 표준 라이브러리 + Zero-Build 정적 웹앱(HTML/CSS/ES Modules). Node.js 빌드 없이 GitHub Actions + GitHub Pages로 **완전 무료** 운영됩니다.
- **실제 GitHub 코딩 잔디 보호**: 매일 자동 동기화 커밋은 `github-actions[bot]` 명의로 실행되므로 본인의 실제 코딩 잔디를 오염시키지 않습니다.
- **임베드 & SVG 지원**: 포트폴리오 메인 페이지 삽입용 `?embed=true` 모드와 GitHub README용 `heatmap.svg`를 자동 생성합니다.
- **다크/라이트 모드 · 4가지 팔레트 · 한/영(`KO`/`EN`) 전환** 기본 지원.

---

## 5-Minute Setup Guide (누구나 5분 만에 시작하기)

### 1. 레포지토리 생성 (Use this template / Fork)
이 레포지토리를 **Use this template** (또는 **Fork**)해서 본인 계정에 생성합니다.
- 레포 이름을 `zotero-grass`로 두면 배포 주소가 자동으로 `https://<your-username>.github.io/zotero-grass/`가 됩니다.
- 더 짧은 주소(`https://<your-username>.github.io/reading/`)를 원하면 레포 이름을 `reading`으로 만드세요.

### 2. Zotero 동기화 & 읽기 전용 API 키 발급
1. Zotero 앱 → **설정(Settings) → 동기화(Sync)**에서 **데이터 동기화(Data Sync)**를 켭니다.
   > 💡 PDF 파일 자체 동기화(300MB 무료 제한)를 켜지 않아도, **논문 메타데이터·태그·PDF 형광펜·메모 동기화는 무료·무제한**입니다.
2. [zotero.org/user/login](https://www.zotero.org/user/login)에서 먼저 로그인한 뒤, 우측 상단 프로필 → **Settings → Security → Applications** (`https://www.zotero.org/settings/security`)로 이동합니다.
   > ⚠️ 로그인하지 않은 상태로 `/settings/keys`에 바로 들어가면 `Access Denied`가 뜰 수 있습니다. 반드시 먼저 로그인한 뒤 이동하세요.
   - 페이지의 **Your userID for use in API calls** (숫자)를 복사합니다.
   - **Create new private key** 클릭 → **Allow library access (읽기 전용)**만 체크하고 쓰기 권한은 모두 해제한 뒤 키를 발급합니다.

### 3. GitHub Secrets 등록
내 레포지토리의 **Settings → Secrets and variables → Actions → New repository secret**에서 2개를 추가합니다.

| Secret Name | Value |
| :--- | :--- |
| `ZOTERO_USER_ID` | Zotero 숫자 User ID |
| `ZOTERO_API_KEY` | 방금 발급한 읽기 전용 API Key |

### 4. `config.json` 수정
레포지토리 루트의 `config.json` 하나만 본인 정보에 맞게 수정합니다.

```json
{
  "profile": {
    "name": "Your Name",
    "handle": "your-github-id",
    "bio": "Reading papers on ...",
    "bioKo": "관심 연구 분야 논문을 꾸준히 읽고 기록합니다.",
    "avatarUrl": "https://github.com/your-github-id.png",
    "portfolioUrl": "https://your-github-id.github.io/",
    "blogBaseUrl": "https://your-github-id.github.io/",
    "githubUrl": "https://github.com/your-github-id",
    "scholarUrl": ""
  },
  "site": {
    "title": "Zotero Grass",
    "defaultLang": "en",
    "defaultTheme": "system",
    "accentPalette": "green"
  },
  "zotero": {
    "timezone": "Asia/Seoul",
    "tags": {
      "reading": "reading",
      "finished": "read",
      "starred": "star",
      "private": "private"
    },
    "privateMode": "mask",
    "privateTitle": "Private Paper",
    "excludedCollections": [],
    "blogExtraPrefixes": ["Blog:", "Review:", "Post:"],
    "countChildNotes": true
  },
  "grass": {
    "minNotesForActive": 1,
    "minHighlightsFallback": 0,
    "noteWeight": 1,
    "highlightWeight": 0,
    "finishedBonus": 0,
    "levelThresholds": [1, 2, 4, 7]
  }
}
```

### 5. GitHub Pages 활성화 & 첫 동기화 실행
1. **Settings → Pages → Build and deployment → Source**를 **`GitHub Actions`**로 선택합니다.
2. **Actions → Sync Zotero Grass → Run workflow** 버튼을 한 번 눌러주세요.
3. 약 30초 뒤 `https://<your-username>.github.io/<repo-name>/`에 내 Zotero 과거 기록까지 자동 복원된 논문 잔디가 올라갑니다! 이후부터는 **매일 밤 23:55 (KST)** 자동으로 동기화됩니다.

---

## Zotero 사용 규칙 (평소 습관 그대로)

### 잔디 활성화 & 농도 기준 (기본값)
- **PDF 형광펜에 메모를 달거나 단독 말풍선/자식 노트를 남긴 개수**를 기준으로 잔디가 켜집니다.
  - **0개**: 빈 칸 (Level 0)
  - **1개**: 연한 잔디 (Level 1)
  - **2~3개**: 중간 잔디 (Level 2)
  - **4~6개**: 진한 잔디 (Level 3)
  - **7개 이상**: 가장 진한 잔디 (Level 4)
- 단순 형광펜만 여러 개 그은 날도 잔디를 켜고 싶다면 `config.json`의 `minHighlightsFallback`을 `5` 등으로 설정하세요.

### 선택적 Zotero 태그 4개
| 태그 | 역할 |
| :--- | :--- |
| `reading` | 논문 라이브러리의 **읽는 중(Reading)** 탭 표시 |
| `read` | **완독(Finished)** 탭 및 완독 카운트 반영 |
| `star` | **추천 논문(⭐ Picks)** 탭 표시 |
| `private` | 제목·저자·링크 숨김 (`"Private Paper"` 마스킹 또는 제외) |

*(그 외 `VLA`, `Robotics`, `LLM` 같은 일반 태그는 자동으로 연구 분야 차트와 필터에 표시됩니다.)*

---

## 내 블로그 리뷰 글 연결하기 (선택 기능)

논문 리뷰 글을 쓴 경우, 아래 **3가지 방법 중 편한 것 하나**만 쓰면 자동으로 연결됩니다.

1. **Zotero `Extra` 필드에 한 줄 추가 (가장 간편):**
   ```text
   Blog: https://your-github-id.github.io/blog/rt-2/
   ```
   *(제목도 같이 지정하려면 `Blog: RT-2 리뷰 | https://...`)*
2. **Zotero 웹 링크 첨부 (Attach Link to URI):**
   논문 우클릭 → *Add Attachment → Attach Link to URI*에 `config.json`의 `blogBaseUrl`로 시작하는 내 블로그 글 주소를 붙이면 자동 인식됩니다.
3. **`data/reviews.json` 매핑 파일:**
   Zotero Item Key, arXiv ID, 또는 DOI로 블로그 URL을 수동 매핑할 수 있습니다.

---

## 포트폴리오 & GitHub README 임베드

### 1. 포트폴리오 페이지에 잔디만 끼워 넣기 (`iframe`)
`?embed=true` 파라미터를 붙이면 헤더/라이브러리를 빼고 **잔디 + 날짜 클릭 논문 패널**만 깔끔하게 표시됩니다. (`theme=dark|light`, `lang=ko|en`, `palette=green|blue|purple|amber` 지원)

```html
<iframe
  src="https://geonpyo-kim.github.io/zotero-grass/?embed=true&theme=light"
  width="100%"
  height="460"
  style="border: 0; border-radius: 12px;"
  loading="lazy"
  title="Paper Reading Grass"
></iframe>
```

### 2. GitHub Profile README에 SVG 잔디 배지 달기
```markdown
[![Paper Reading Grass](https://geonpyo-kim.github.io/zotero-grass/heatmap.svg)](https://geonpyo-kim.github.io/zotero-grass/)
```

---

## Local Preview & Testing (로컬 실행 — Node.js 불필요)

Python 3.9+만 있으면 바로 로컬에서 테스트할 수 있습니다.

```bash
# 1. 단위 테스트 (프라이버시, 타임존, 잔디 레벨, 블로그 3중 매칭 검증)
python scripts/test_sync.py -v

# 2. (선택) 내 실제 Zotero 데이터로 로컬 테스트
# PowerShell:
$env:ZOTERO_API_KEY="your_key"
$env:ZOTERO_USER_ID="your_id"
python scripts/sync_zotero.py

# 3. 로컬 웹 미리보기 (http://localhost:8000)
python -m http.server 8000 --directory site
```

---

## License

MIT © [Geonpyo Kim](https://geonpyo-kim.github.io/)
