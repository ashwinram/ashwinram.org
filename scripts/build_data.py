#!/usr/bin/env python3
"""Compile all migrated WordPress posts, verified post-2019 entries, updated pages, and archived papers into data/site-data.json."""

import html
import json
import os
import re
from urllib.parse import urlparse

SCRATCH = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/76328285-c409-4527-89a8-9595689ec797/scratch"
PAPERS_DIR = "/home/antigravity/public/papers"
OUT_PATH = "/home/antigravity/data/site-data.json"

os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

wp_posts = json.load(open(f"{SCRATCH}/wp_posts.json"))
wp_pages = json.load(open(f"{SCRATCH}/wp_pages.json"))

LEGACY_PAPER_MAP = {
    "er-95-09.ps": "er-95-09.pdf",
    "er-96-04.rtf": "er-96-04.pdf",
    "er-98-04.doc": "er-98-04.pdf",
    "git-cc-03-01.ps.zip": "git-cc-03-01.pdf",
    "git-cc-97-08.ps.Z": "git-cc-97-08.pdf",
}

AVAILABLE_PAPERS = set(os.listdir(PAPERS_DIR))


def clean_html_text(s: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", s or "")
    txt = html.unescape(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def slugify(s: str) -> str:
    s = html.unescape(s).lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def rewrite_content(content: str):
    """Rewrite legacy Georgia Tech paper links, WordPress links, broken proxy images, and clean messy inline styles."""
    archived_papers = []

    def repl_gatech_paper(m):
        prefix = m.group(1)
        fname = m.group(2)
        mapped = LEGACY_PAPER_MAP.get(fname, fname)
        if mapped in AVAILABLE_PAPERS:
            if mapped not in archived_papers:
                archived_papers.append(mapped)
            return f"{prefix}/papers/{mapped}"
        return m.group(0)

    # Rewrite hrefs to Georgia Tech papers
    content = re.sub(
        r'(href=["\'])https?://(?:www|sites)\.cc\.gatech\.edu/(?:faculty|fac)/ashwin/papers/([^"\']+)',
        repl_gatech_paper,
        content,
        flags=re.I,
    )

    # Update displayed text for converted legacy papers inside anchor text
    for old_f, new_f in LEGACY_PAPER_MAP.items():
        content = content.replace(
            f"www.cc.gatech.edu/faculty/ashwin/papers/{old_f}",
            f"ashwinram.org/papers/{new_f}",
        )
    content = re.sub(
        r"(?:http://)?www\.cc\.gatech\.edu/faculty/ashwin/papers/",
        "ashwinram.org/papers/",
        content,
        flags=re.I,
    )

    # Fix book cover and portrait image URLs
    content = re.sub(
        r"https?://i\d\.wp\.com/www\.cc\.gatech\.edu/faculty/ashwin/gdl/cover\.gif(?:\?[^\"']*)?",
        "/images/gdl-cover.gif",
        content,
        flags=re.I,
    )
    content = re.sub(
        r"https?://i\d\.wp\.com/www\.cc\.gatech\.edu/faculty/ashwin/ashwin\.jpg(?:\?[^\"']*)?",
        "/images/ashwin.jpg",
        content,
        flags=re.I,
    )
    # Remove dead Springer cover proxy image
    content = re.sub(
        r'<img[^>]*images\.springer\.com[^>]*>',
        "",
        content,
        flags=re.I,
    )

    # Rewrite internal cognitivecomputing.wordpress.com / ashwinram.org links to relative paths
    content = re.sub(
        r'(href=["\'])https?://(?:cognitivecomputing\.wordpress\.com|ashwinram\.org)(/[^"\']*)',
        r"\1\2",
        content,
        flags=re.I,
    )

    # Strip WordPress-specific noisy inline styles that break modern typography
    content = re.sub(r'\s*style="[^"]*color:\s*var\(--color-text\)[^"]*"', "", content, flags=re.I)
    content = re.sub(r'\s*style="[^"]*color:\s*var\(--color-neutral-600\)[^"]*"', "", content, flags=re.I)
    content = re.sub(r'\s*style="[^"]*font-family:[^"]*"', "", content, flags=re.I)

    # Normalize YouTube iframes into responsive embeds
    content = re.sub(
        r'<span class="embed-youtube"[^>]*>\s*(<iframe[^>]+></iframe>)\s*</span>',
        r'<div class="video-embed">\1</div>',
        content,
        flags=re.I | re.S,
    )
    # Wrap standalone YouTube iframes if not already wrapped
    def wrap_iframe(m):
        tag = m.group(0)
        return f'<div class="video-embed">{tag}</div>'

    if 'class="video-embed"' not in content:
        content = re.sub(r"<iframe[^>]*youtube[^>]*></iframe>", wrap_iframe, content, flags=re.I)

    return content, archived_papers


def extract_wp_path(url: str, date_str: str, slug: str) -> str:
    parsed = urlparse(url)
    path = parsed.path
    if path and path != "/":
        return path if path.endswith("/") else path + "/"
    y, m, d = date_str[:10].split("-")
    return f"/{y}/{m}/{d}/{slug}/"


posts = []
papers_index = {}

# 1) Migrate all 172 WordPress posts
for p in wp_posts:
    date_iso = p["date"][:10]
    slug = p["slug"]
    title = html.unescape(p["title"]).strip()
    wp_path = extract_wp_path(p["URL"], date_iso, slug)
    cleaned_html, linked_papers = rewrite_content(p.get("content", ""))

    cats = [html.unescape(c) for c in p.get("categories", {}).keys()]
    tags = [html.unescape(t) for t in p.get("tags", {}).keys()]

    # Build clean excerpt (first ~240 chars of plain text)
    plain = clean_html_text(cleaned_html)
    excerpt = plain[:260].rsplit(" ", 1)[0] + ("…" if len(plain) > 260 else "")

    entry = {
        "id": f"wp-{p['ID']}",
        "slug": slug,
        "path": wp_path,
        "date": date_iso,
        "year": int(date_iso[:4]),
        "title": title,
        "excerpt": excerpt,
        "content": cleaned_html,
        "categories": cats,
        "tags": tags,
        "papers": linked_papers,
        "kind": "talk" if "Talks" in cats else ("paper" if linked_papers else ("book" if "Books" in cats else "article")),
        "source": "wordpress",
    }
    posts.append(entry)

    for pf in linked_papers:
        if pf not in papers_index:
            fpath = os.path.join(PAPERS_DIR, pf)
            size_kb = round(os.path.getsize(fpath) / 1024) if os.path.exists(fpath) else 0
            papers_index[pf] = {
                "filename": pf,
                "url": f"/papers/{pf}",
                "title": title,
                "year": int(date_iso[:4]),
                "date": date_iso,
                "postPath": wp_path,
                "postSlug": slug,
                "categories": cats,
                "sizeKb": size_kb,
                "converted": pf in LEGACY_PAPER_MAP.values(),
            }

# 2) Add verified post-2019 entries (Google & PARC patents, Google Cloud OCTO pieces, talks, podcasts, Forbes articles)
NEW_ENTRIES = [
    {
        "slug": "scalable-high-accuracy-transactional-agents-patent",
        "date": "2026-08-04",
        "title": "Patent: Scalable High-Accuracy Transactional Agents",
        "kind": "patent",
        "categories": ["Patents", "Agents", "Language", "Learning"],
        "tags": ["transactional agents", "conversational ai", "llm", "natural language", "google cloud"],
        "meta": {
            "patentNumber": "US12700400B2",
            "publicationNumber": "US20250078820A1",
            "filingDate": "2024-06-13",
            "grantDate": "2026-08-04",
            "assignee": "Google LLC",
            "inventors": "Aishwariya Pattabiraman, Scott Bradley Huffman, Siddhartha Reddy Jonnalagadda, Ashwin Ram, Lee Boonstra, Erick Armbrust, Jack Fales, Yingchao Huang, Adrian Otto, Matthew O'Connor",
            "externalUrl": "https://patents.google.com/patent/US12700400B2/en",
        },
        "content": """
<p>This U.S. patent describes a multi-stage modular architecture for building scalable, high-accuracy conversational transactional agents—systems capable of completing complex real-world transactions (such as ordering from large catalogs or executing multi-step customer service workflows) while reliably maintaining conversational state across turns.</p>
<p>The architecture decouples natural language understanding from domain-specific catalog matching: an instruction-prompted LLM-based semantic understander translates multi-turn conversational input into a structured JSON representation grounded in current action state and dialog history, while a fine-tuned two-tower encoder and fast nearest-neighbor semantic matcher map items and modifiers to exact catalog entries and API payloads.</p>
<div class="citation-card">
  <div class="citation-label">U.S. Patent Granted</div>
  <h4>Scalable High-Accuracy Transactional Agents</h4>
  <p><strong>Patent No.:</strong> US12700400B2 (Publication: US20250078820A1) · <strong>Granted:</strong> August 4, 2026 · <strong>Filed:</strong> June 13, 2024</p>
  <p><strong>Assignee:</strong> Google LLC</p>
  <p><strong>Inventors:</strong> Aishwariya Pattabiraman, Scott Bradley Huffman, Siddhartha Reddy Jonnalagadda, Ashwin Ram, Lee Boonstra, Erick Armbrust, Jack Fales, Yingchao Huang, Adrian Otto, Matthew O'Connor</p>
  <p><a class="btn-inline" href="https://patents.google.com/patent/US12700400B2/en" target="_blank" rel="noopener">View on Google Patents →</a></p>
</div>
""",
    },
    {
        "slug": "your-agents-are-leaving-the-building",
        "date": "2026-03-17",
        "title": "Your Agents Are Leaving the Building: Cross-Enterprise Agentic AI",
        "kind": "article",
        "categories": ["Agents", "Opinion", "Learning"],
        "tags": ["agentic ai", "multi-agent systems", "google cloud", "enterprise ai", "protocols"],
        "meta": {
            "venue": "Google Cloud Blog — Ask OCTO",
            "externalUrl": "https://cloud.google.com/transform/your-agents-are-leaving-the-building-ask-octo",
        },
        "content": """
<p>Enterprise AI agents are rapidly moving beyond internal company walls to collaborate with agents owned by partners, suppliers, and customers across commerce, finance, legal, and customer experience. In this Google Cloud Office of the CTO (<em>Ask OCTO</em>) piece, I examine what it takes to scale multi-enterprise agentic ecosystems safely and reliably.</p>
<p>Extending agents across organizational boundaries relies on a federated architecture built on standardized protocols such as <strong>MCP</strong> and <strong>A2A</strong> for agent communication and <strong>UCP</strong> and <strong>AP2</strong> for commerce transactions—evolving toward intent-based communication without bespoke integrations. That autonomy requires a new trust architecture combining zero-trust verifiable agent identity, dynamic data contracts, and system-level evaluation through large-scale agent sandboxes and digital twins of multi-enterprise agent networks.</p>
<div class="citation-card">
  <div class="citation-label">Google Cloud Transform · Ask OCTO</div>
  <h4>Your agents are leaving the building</h4>
  <p>Featured perspective by Ashwin Ram alongside Google Cloud Office of the CTO leaders · March 17, 2026</p>
  <p><a class="btn-inline" href="https://cloud.google.com/transform/your-agents-are-leaving-the-building-ask-octo" target="_blank" rel="noopener">Read on Google Cloud Blog →</a></p>
</div>
""",
    },
    {
        "slug": "how-ai-is-changing-customer-experience-advancing-customer-agents",
        "date": "2025-10-08",
        "title": "Advancing Customer Agents: How AI Is Changing Customer Experience",
        "kind": "article",
        "categories": ["Agents", "Language", "Opinion"],
        "tags": ["agentic ai", "conversational ai", "customer experience", "google cloud"],
        "meta": {
            "venue": "Google Cloud Blog — Office of the CTO",
            "externalUrl": "https://cloud.google.com/transform/how-ai-is-changing-customer-experience",
        },
        "content": """
<p>AI is transforming customer experience from basic rule-based personalization into deep, context-aware interaction at scale—amplifying human expertise rather than replacing it. In this Google Cloud OCTO feature (<em>Advancing customer agents</em>), I discuss how modern customer agents combine unified data foundations, intent understanding, and transparent trust practices to resolve complex issues proactively.</p>
<p>As customer-facing agents grow more capable, organizations must design for both seamless automation and high-empathy human handoffs—preparing for an emerging ecosystem where businesses increasingly interact not only with customers directly, but also with customers' own personal AI agents.</p>
<div class="citation-card">
  <div class="citation-label">Google Cloud Transform</div>
  <h4>How AI is changing customer experience — Advancing customer agents</h4>
  <p>Google Cloud Office of the CTO · October 8, 2025</p>
  <p><a class="btn-inline" href="https://cloud.google.com/transform/how-ai-is-changing-customer-experience" target="_blank" rel="noopener">Read on Google Cloud Blog →</a></p>
</div>
""",
    },
    {
        "slug": "independent-server-secure-data-exchange-patent",
        "date": "2025-03-04",
        "title": "Patent: Utilizing an Independent Server to Facilitate Secure Exchange of Data",
        "kind": "patent",
        "categories": ["Patents", "Agents", "Language", "Web / Web 2.0"],
        "tags": ["privacy", "conversational ai", "security", "google cloud"],
        "meta": {
            "patentNumber": "US12244568B2",
            "publicationNumber": "WO2024019767A1",
            "filingDate": "2022-08-23",
            "grantDate": "2025-03-04",
            "assignee": "Google LLC",
            "inventors": "Akshay Goel, Jonathan Eccles, Nitin Khandelwal, Sarvjeet Singh, David Sanchez, Ashwin Ram",
            "externalUrl": "https://patents.google.com/patent/US12244568B2/en",
        },
        "content": """
<p>This U.S. patent introduces methods and systems using an independent mediating server to enable privacy-preserving, secure data exchange between multiple disparate parties—such as an automated assistant operating on a client device and external third-party applications.</p>
<p>By processing client data through a learned encoder-decoder transformation into opaque representations prior to transmission, the architecture protects sensitive user information while still enabling automated assistants and external services to coordinate seamlessly.</p>
<div class="citation-card">
  <div class="citation-label">U.S. Patent Granted</div>
  <h4>Method(s) and system(s) for utilizing an independent server to facilitate secure exchange of data</h4>
  <p><strong>Patent No.:</strong> US12244568B2 (PCT: WO2024019767A1) · <strong>Granted:</strong> March 4, 2025 · <strong>Filed:</strong> August 23, 2022</p>
  <p><strong>Assignee:</strong> Google LLC</p>
  <p><strong>Inventors:</strong> Akshay Goel, Jonathan Eccles, Nitin Khandelwal, Sarvjeet Singh, David Sanchez, Ashwin Ram</p>
  <p><a class="btn-inline" href="https://patents.google.com/patent/US12244568B2/en" target="_blank" rel="noopener">View on Google Patents →</a></p>
</div>
""",
    },
    {
        "slug": "what-gemini-2-0-means-for-you",
        "date": "2025-02-24",
        "title": "What Gemini 2.0 Means for You: Multimodal Reasoning & Enterprise AI",
        "kind": "article",
        "categories": ["Agents", "Learning", "Opinion"],
        "tags": ["gemini", "multimodal ai", "agentic ai", "google cloud", "enterprise ai"],
        "meta": {
            "venue": "Google Cloud Blog — Office of the CTO",
            "externalUrl": "https://cloud.google.com/transform/gemini-2-0-what-it-means-for-you",
        },
        "content": """
<p>In this Google Cloud Office of the CTO perspective on Gemini 2.0, we explore the shift from pattern-matching token prediction toward genuine multimodal fusion, multi-step reasoning, and autonomous AI agents capable of planning and complex cognitive work.</p>
<p>Key enterprise imperatives highlighted in the piece include investing in workforce AI literacy, leveraging synthetic data generation and automated LLM-based evaluation to accelerate iteration, deploying confidential and on-site ML inference for regulated industries, and embedding ethical accountability and workflow integration from day one.</p>
<div class="citation-card">
  <div class="citation-label">Google Cloud Transform</div>
  <h4>What Gemini 2.0 means for you</h4>
  <p>Google Cloud Office of the CTO · February 24, 2025</p>
  <p><a class="btn-inline" href="https://cloud.google.com/transform/gemini-2-0-what-it-means-for-you" target="_blank" rel="noopener">Read on Google Cloud Blog →</a></p>
</div>
""",
    },
    {
        "slug": "ask-octo-closing-the-ai-skills-gap",
        "date": "2024-11-21",
        "title": "Ask OCTO: Closing the AI Skills Gap",
        "kind": "article",
        "categories": ["Education", "Learning", "Opinion"],
        "tags": ["ai skills", "education", "google cloud", "enterprise ai"],
        "meta": {
            "venue": "Google Cloud Blog — Ask OCTO",
            "externalUrl": "https://cloud.google.com/transform/ask-octo-closing-the-ai-skills-gap-training-for-ai",
        },
        "content": """
<p>Building production AI systems requires far more than prompt engineering or isolated modeling—it demands interdisciplinary teams spanning cloud ML/data infrastructure, human-centered UX prototyping, cross-platform application engineering, and core distributed systems.</p>
<p>In this <em>Ask OCTO</em> essay on Google Cloud Transform, I break down the four complementary roles organizations need to hire and cultivate to close the enterprise AI skills gap: AI/ML/Data engineers operating cloud model pipelines and MLOps, UX designers and rapid prototypers crafting AI-native experiences, application developers delivering consistency across platforms, and core systems engineers managing real-time ingestion, networking, and compute infrastructure.</p>
<div class="citation-card">
  <div class="citation-label">Google Cloud Transform · Ask OCTO</div>
  <h4>Ask OCTO: Closing the AI skills gap</h4>
  <p>By Ashwin Ram &amp; Google Cloud Office of the CTO · November 21, 2024</p>
  <p><a class="btn-inline" href="https://cloud.google.com/transform/ask-octo-closing-the-ai-skills-gap-training-for-ai" target="_blank" rel="noopener">Read on Google Cloud Blog →</a></p>
</div>
""",
    },
    {
        "slug": "mitigating-latency-spoken-input-guided-selection-patent",
        "date": "2024-04-18",
        "title": "Patent Application: Mitigating Latency in Spoken Input Guided Selection",
        "kind": "patent",
        "categories": ["Patents", "Agents", "Language"],
        "tags": ["voice ui", "conversational ai", "natural language", "google cloud"],
        "meta": {
            "patentNumber": "US20240126501A1",
            "publicationNumber": "WO2024086048A1",
            "filingDate": "2022-12-13",
            "grantDate": "Published 2024-04-18",
            "assignee": "Google LLC",
            "inventors": "Adrian Otto, William Byrne, Ashwin Ram",
            "externalUrl": "https://patents.google.com/patent/US20240126501A1/en",
        },
        "content": """
<p>This patent publication addresses one of the central usability bottlenecks in voice-driven interfaces: perceived latency during multi-item selection tasks. The invention enables a user to navigate and select subsets of items from a large candidate catalog using purely spoken input while receiving low-latency, responsive visual guidance that keeps the interaction fluid and natural.</p>
<div class="citation-card">
  <div class="citation-label">Patent Publication</div>
  <h4>Mitigating latency in spoken input guided selection of item(s)</h4>
  <p><strong>Publication No.:</strong> US20240126501A1 (PCT: WO2024086048A1) · <strong>Published:</strong> April 18, 2024 · <strong>Filed:</strong> December 13, 2022</p>
  <p><strong>Assignee:</strong> Google LLC</p>
  <p><strong>Inventors:</strong> Adrian Otto, William Byrne, Ashwin Ram</p>
  <p><a class="btn-inline" href="https://patents.google.com/patent/US20240126501A1/en" target="_blank" rel="noopener">View on Google Patents →</a></p>
</div>
""",
    },
    {
        "slug": "podcast-google-talks-filter-bubbles-explore-vs-exploit",
        "date": "2022-06-27",
        "title": "Podcast: Filter Bubbles, Conversational AI, and Explore vs. Exploit",
        "kind": "talk",
        "categories": ["Talks", "Agents", "Language", "Learning", "Opinion"],
        "tags": ["conversational ai", "natural language", "Learning", "google cloud"],
        "meta": {
            "venue": "Intel InTechnology / What That Means Podcast with Camille Morhardt",
            "externalUrl": "https://www.youtube.com/watch?v=JVqGxfuqzGw",
        },
        "content": """
<p>Why is it still so hard for artificial intelligence to hold a natural, open-ended conversation with a human? And how should intelligent systems balance personalization with serendipity—avoiding echo chambers and confirmation bias?</p>
<p>In this episode of Intel's <em>What That Means</em> / <em>InTechnology</em> podcast hosted by Camille Morhardt, I discuss how natural language processing interprets context, why AI systems must continuously balance exploration and exploitation, and how organizations secure the data used to train production AI models.</p>
<address>Interview on Intel's What That Means / InTechnology Podcast with Camille Morhardt, June 2022.</address>
<div class="video-embed">
  <iframe src="https://www.youtube.com/embed/JVqGxfuqzGw" title="Google Talks Filter Bubbles: Explore vs. Exploit" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
</div>
""",
    },
    {
        "slug": "innovating-with-ai-future-drinks-expo-2022",
        "date": "2022-05-17",
        "title": "Innovating with AI — Future Drinks Expo 2022",
        "kind": "talk",
        "categories": ["Talks", "Learning", "Opinion"],
        "tags": ["enterprise ai", "google cloud", "innovation"],
        "meta": {
            "venue": "Future Drinks Expo Conference, San Francisco, May 2022",
            "externalUrl": "https://www.youtube.com/shorts/JKPNgO0EfOE",
        },
        "content": """
<p>A keynote appearance at the 2022 Future Drinks Expo Conference in San Francisco sharing practical perspectives on how AI, machine learning, and cloud data platforms are transforming traditional consumer industries—from supply chain optimization and product innovation to personalized customer engagement.</p>
<address>Keynote speaker at Future Drinks Expo Conference, San Francisco, CA, May 17, 2022.</address>
<p><a class="btn-inline" href="https://www.youtube.com/shorts/JKPNgO0EfOE" target="_blank" rel="noopener">Watch Event Highlight Clip →</a></p>
""",
    },
    {
        "slug": "reimagining-customer-experience-with-conversational-ai",
        "date": "2021-12-01",
        "title": "Reimagining Your Customer Experience With Conversational AI",
        "kind": "article",
        "categories": ["Agents", "Language", "Opinion"],
        "tags": ["conversational ai", "natural language", "google cloud", "customer experience"],
        "meta": {
            "venue": "Forbes — Google Cloud BrandVoice",
            "externalUrl": "https://www.forbes.com/sites/googlecloud/2021/12/01/reimagining-your-customer-experience-with-conversational-ai/",
        },
        "content": """
<p>Conversational AI has matured rapidly from rigid command-and-control voice menus into natural, ubiquitous, and scalable experiences powered by modern language models and cloud platforms. In this Forbes piece, I examine three breakthroughs reshaping customer interactions—natural understanding via transformer models like BERT, ubiquitous cross-device touchpoints, and scalable, production-vetted cloud AI services.</p>
<div class="citation-card">
  <div class="citation-label">Forbes · Google Cloud BrandVoice</div>
  <h4>Reimagining Your Customer Experience With Conversational AI</h4>
  <p>By Ashwin Ram · December 1, 2021</p>
  <p><a class="btn-inline" href="https://www.forbes.com/sites/googlecloud/2021/12/01/reimagining-your-customer-experience-with-conversational-ai/" target="_blank" rel="noopener">Read on Forbes →</a></p>
</div>
""",
    },
    {
        "slug": "ieee-ccem-2021-keynote-conversational-ai",
        "date": "2021-10-28",
        "title": "Keynote: Conversational AI — Getting Computers to Talk Like You and Me",
        "kind": "talk",
        "categories": ["Talks", "Agents", "Language", "Learning"],
        "tags": ["conversational ai", "natural language", "google cloud"],
        "meta": {
            "venue": "10th IEEE International Conference on Cloud Computing in Emerging Markets (IEEE CCEM 2021)",
            "externalUrl": "http://2021.ieeeccem.org/",
        },
        "content": """
<p>Human conversation feels effortless to a five-year-old, yet remains one of the deepest open challenges in artificial intelligence—requiring common sense, memory, context tracking, social awareness, and real-time grounding. In this keynote at the 10th IEEE International Conference on Cloud Computing in Emerging Markets (IEEE CCEM 2021), I traced the evolution of conversational AI from early dialogue systems to modern cloud-scale neural models and explored what is required to make machines truly conversational.</p>
<div class="citation-card">
  <div class="citation-label">Conference Keynote</div>
  <h4>Conversational AI: Getting computers to talk like You and Me</h4>
  <p>10th IEEE International Conference on Cloud Computing in Emerging Markets (IEEE CCEM 2021) · October 2021</p>
</div>
""",
    },
    {
        "slug": "simplifying-conversational-ai-one-interaction-at-a-time",
        "date": "2020-02-26",
        "title": "Simplifying Conversational AI, One Interaction At A Time",
        "kind": "article",
        "categories": ["Agents", "Language", "Opinion"],
        "tags": ["conversational ai", "voice ui", "natural language", "google cloud"],
        "meta": {
            "venue": "Forbes — Google Cloud BrandVoice",
            "externalUrl": "https://www.forbes.com/sites/googlecloud/people/ashwinram1/",
        },
        "content": """
<p>What if we could speak with our devices, cars, and homes just as naturally as we speak with our friends? In this Forbes article, I explore how voice and conversational interfaces are becoming the simplest, most intuitive bridge between humans and complex cloud intelligence—and what engineering and design challenges must be solved to make every interaction feel effortless.</p>
<div class="citation-card">
  <div class="citation-label">Forbes · Google Cloud BrandVoice</div>
  <h4>Simplifying Conversational AI, One Interaction At A Time</h4>
  <p>By Ashwin Ram · February 26, 2020</p>
  <p><a class="btn-inline" href="https://www.forbes.com/sites/googlecloud/people/ashwinram1/" target="_blank" rel="noopener">View Author Archive on Forbes →</a></p>
</div>
""",
    },
    {
        "slug": "patent-hosted-services-generalized-health-wellness-model",
        "date": "2018-02-20",
        "title": "Patent: Hosted Services Based on a Generalized Health & Wellness Program Model",
        "kind": "patent",
        "categories": ["Patents", "Health & Wellness", "Agents", "Learning"],
        "tags": ["healthcare", "behavior change", "digital health", "parc"],
        "meta": {
            "patentNumber": "US9898789B2",
            "publicationNumber": "CA2848046C",
            "filingDate": "2014-04-01",
            "grantDate": "2018-02-20 (CA: 2020-10-27)",
            "assignee": "Palo Alto Research Center Incorporated (PARC)",
            "inventors": "Ashwin Ram, Gregory Michael Youngblood, Peter L. Pirolli, Lester D. Nelson, Jesse Vig, Shane P. Ahern, Jonathan Rubin, Christina Pavlopoulou",
            "externalUrl": "https://patents.google.com/patent/US9898789B2/en",
        },
        "content": """
<p>Developed as part of the Digital Health &amp; Interactive Intelligence program at Xerox PARC, this granted U.S. (and Canadian, CA2848046C) patent describes a generalized platform for authoring, hosting, and dynamically adapting individualized health and wellness coaching programs using reusable behavior-change primitives and modules.</p>
<div class="citation-card">
  <div class="citation-label">U.S. &amp; Canadian Patent Granted</div>
  <h4>Method and a system for providing hosted services based on a generalized model of a health/wellness program</h4>
  <p><strong>Patent No.:</strong> US9898789B2 / CA2848046C · <strong>Granted:</strong> February 20, 2018 (CA: October 27, 2020)</p>
  <p><strong>Assignee:</strong> Palo Alto Research Center Incorporated (Xerox PARC)</p>
  <p><strong>Inventors:</strong> Ashwin Ram, Gregory Michael Youngblood, Peter L. Pirolli, Lester D. Nelson, Jesse Vig, Shane P. Ahern, Jonathan Rubin, Christina Pavlopoulou</p>
  <p><a class="btn-inline" href="https://patents.google.com/patent/US9898789B2/en" target="_blank" rel="noopener">View on Google Patents →</a></p>
</div>
""",
    },
    {
        "slug": "patent-automatic-objective-reporting-wearable-sensors",
        "date": "2017-06-06",
        "title": "Patent: Automatic Objective Reporting via Wearable Sensors",
        "kind": "patent",
        "categories": ["Patents", "Health & Wellness", "Learning"],
        "tags": ["healthcare", "wearables", "digital health", "parc"],
        "meta": {
            "patentNumber": "US9672482B2",
            "filingDate": "2014-06-11",
            "grantDate": "2017-06-06",
            "assignee": "Palo Alto Research Center Incorporated (PARC)",
            "inventors": "Jonathan Rubin, Gregory Michael Youngblood, Ashwin Ram, Peter L. Pirolli, Jesse Vig, Shane P. Ahern, Lester D. Nelson",
            "externalUrl": "https://patents.google.com/patent/US9672482B2/en",
        },
        "content": """
<p>This granted PARC patent presents a system and method for automatically tracking and reporting progress toward personal health, exercise, and lifestyle goals by analyzing continuous physiological, activity, and environmental signals captured from wearable and mobile sensors—eliminating the friction of manual self-reporting.</p>
<div class="citation-card">
  <div class="citation-label">U.S. Patent Granted</div>
  <h4>System and method for automatic objective reporting via wearable sensors</h4>
  <p><strong>Patent No.:</strong> US9672482B2 · <strong>Granted:</strong> June 6, 2017 · <strong>Filed:</strong> June 11, 2014</p>
  <p><strong>Assignee:</strong> Palo Alto Research Center Incorporated (Xerox PARC)</p>
  <p><strong>Inventors:</strong> Jonathan Rubin, Gregory Michael Youngblood, Ashwin Ram, Peter L. Pirolli, Jesse Vig, Shane P. Ahern, Lester D. Nelson</p>
  <p><a class="btn-inline" href="https://patents.google.com/patent/US9672482B2/en" target="_blank" rel="noopener">View on Google Patents →</a></p>
</div>
""",
    },
]

for idx, ne in enumerate(NEW_ENTRIES):
    y, m, d = ne["date"].split("-")
    path = f"/{y}/{m}/{d}/{ne['slug']}/"
    plain = clean_html_text(ne["content"])
    excerpt = plain[:260].rsplit(" ", 1)[0] + ("…" if len(plain) > 260 else "")
    posts.append({
        "id": f"new-{idx+1}",
        "slug": ne["slug"],
        "path": path,
        "date": ne["date"],
        "year": int(y),
        "title": ne["title"],
        "excerpt": excerpt,
        "content": ne["content"].strip(),
        "categories": ne["categories"],
        "tags": ne["tags"],
        "papers": [],
        "kind": ne["kind"],
        "meta": ne.get("meta", {}),
        "source": "curated-2026",
    })

# Sort all posts newest first
posts.sort(key=lambda x: (x["date"], x["id"]), reverse=True)

# 3) Parse all 33 alumni cleanly from the existing Students page so ZERO students are lost and ZERO broken thumbnails remain
students_raw = [p for p in wp_pages if p["slug"] == "ccl-team"][0]["content"]
alumni_items = []
for row_html in re.findall(r"<tr[^>]*>(.*?)</tr>", students_raw, flags=re.S | re.I):
    tds = re.findall(r"<td[^>]*>(.*?)</td>", row_html, flags=re.S | re.I)
    if len(tds) >= 2:
        cell = tds[1]
    elif tds:
        cell = tds[0]
    else:
        continue
    # Rewrite internal links and strip broken student home.cc.gatech.edu / ~user links while keeping link text
    cell = re.sub(
        r'https?://(?:cognitivecomputing\.wordpress\.com|ashwinram\.org)(/[^"\']*)',
        r"\1",
        cell,
        flags=re.I,
    )
    cell = re.sub(
        r'<a[^>]*href=["\']https?://(?:home|www)\.cc\.gatech\.edu/(?:~|%7e|ssahay)[^"\']*["\'][^>]*>(.*?)</a>',
        r"\1",
        cell,
        flags=re.I | re.S,
    )
    cell = re.sub(r'\s*style="[^"]*"', "", cell, flags=re.I)
    cell = re.sub(r"<span[^>]*>(.*?)</span>", r"\1", cell, flags=re.I | re.S)
    text_check = clean_html_text(cell)
    if text_check:
        alumni_items.append(cell.strip())

# Build the 5 updated editorial pages
students_list_html = (
    '<p class="lead-note">Note: Prof. Ram is Distinguished Engineer &amp; Senior Director of AI in the Office of the CTO at Google Cloud, and maintains an Adjunct Associate Professor position in the College of Computing at Georgia Tech.</p>'
    '<div class="alumni-grid">'
    + "".join(f'<div class="alumni-card">{item}</div>' for item in alumni_items)
    + "</div>"
)

pages = {
    "ashwinram": {
        "slug": "ashwinram",
        "path": "/ashwinram/",
        "title": "About Me",
        "subtitle": "Researcher, technologist, entrepreneur, and closet anthropologist.",
        "content": """
<div class="bio-header-card">
  <img src="/images/ashwin.jpg" alt="Dr. Ashwin Ram" class="bio-portrait" />
  <div class="bio-lead">
    <p>Ashwin Ram is a distinguished AI researcher, technologist, and entrepreneur. Inspired by family lore about a famous ancestor [1], he survived boarding school to make it to <a href="https://home.iitd.ac.in/" target="_blank" rel="noopener">IIT Delhi</a>, where he won the President of India’s Gold Medal but nearly wore out his soles in the process [2]. He traveled 12,000 km to the <a href="https://siebelschool.illinois.edu/" target="_blank" rel="noopener">University of Illinois</a> to meet the girl whom he would marry, only to discover she had been in college with him all along.</p>
    <p>Ashwin then hopped over to <a href="https://cpsc.yale.edu/" target="_blank" rel="noopener">Yale University</a> for his PhD, where as an engineer in a liberal arts school he discovered the human side of AI. He became a professor of AI and Human-Centered Computing at <a href="https://www.cc.gatech.edu/people/ashwin-ram" target="_blank" rel="noopener">Georgia Tech</a> [3], interspersing his academic career with four startups that helped him understand how to connect technology, product, and business (two acquired, two failed, but who’s counting?).</p>
    <p>He moved on to <a href="https://www.parc.com/" target="_blank" rel="noopener">Xerox PARC</a> to lead the Interactive Intelligence area, creating their Digital Health program and almost doing another startup in the bargain. (He promises to share that story over a Scotch sometime.) Ashwin then joined <a href="https://www.amazon.science/author/ashwin-ram" target="_blank" rel="noopener">Amazon</a> to bring Conversational AI to Alexa; there, he created and led the <a href="https://www.amazon.science/alexa-prize" target="_blank" rel="noopener">Alexa Prize</a> competition with a million-dollar grand challenge.</p>
    <p>Today, Ashwin is <strong>Distinguished Engineer &amp; Senior Director of AI</strong> in the <a href="https://cloud.google.com/transform" target="_blank" rel="noopener">Office of the CTO at Google Cloud</a>, working at the frontier of enterprise, conversational, and multi-enterprise agentic AI—and continues to serve as an Adjunct Associate Professor at Georgia Tech. On a personal note, Ashwin is a closet anthropologist and loves travel, people, and culture.</p>
  </div>
</div>

<h3>Fun Facts (Two Truths and a Lie)</h3>
<ol class="fun-facts">
  <li><strong>[1]</strong> Ashwin’s great-grandfather was personally knighted by King George V at Buckingham Palace. Sure beats playing at King Arthur in grade school.</li>
  <li><strong>[2]</strong> One long hot summer month, Ashwin bicycled 1,600 km down the west coast of India from Mumbai to Kanyakumari without tents or maps on a bike with no gears. Make that one VERY long hot summer month.</li>
  <li><strong>[3]</strong> Ashwin declined an opportunity to be the external member of Larry Page’s thesis committee. Graph search over a network of servers? How hard could that be anyway?</li>
</ol>

<h3>Academic Genealogy</h3>
<ul class="genealogy-list">
  <li><strong>MS Advisor:</strong> Gerald F. DeJong, Ph.D. Computer Science, 1979, Yale University — <em>“Skimming Stories in Real Time: An Experiment in Integrated Understanding”</em>.</li>
  <li><strong>PhD Advisor (and Gerald DeJong’s advisor):</strong> <a href="https://en.wikipedia.org/wiki/Roger_Schank" target="_blank" rel="noopener">Roger C. Schank</a>, Ph.D. Linguistics, 1969, University of Texas at Austin — <em>“A Conceptual-Dependency Representation for a Computer-Oriented Semantics”</em>.</li>
  <li><strong>His advisor:</strong> <a href="https://en.wikipedia.org/wiki/Jacob_L._Mey" target="_blank" rel="noopener">Jacob L. Mey</a>, Ph.D. Linguistics, 1959, University of Copenhagen — <em>“La catégorie du nombre en finnois moderne”</em>.</li>
  <li><strong>His advisor:</strong> <a href="https://en.wikipedia.org/wiki/Louis_Hjelmslev" target="_blank" rel="noopener">Louis Hjelmslev</a>, M.A. Linguistics, 1932, University of Copenhagen — <em>“Études baltiques”</em>.</li>
  <li><strong>His advisor:</strong> <a href="https://en.wikipedia.org/wiki/Holger_Pedersen_(linguist)" target="_blank" rel="noopener">Holger Pedersen</a>, Ph.D. Linguistics, 1897, University of Copenhagen — <em>“Aspiration in Irish”</em>.</li>
  <li><strong>His advisor:</strong> <a href="https://en.wikipedia.org/wiki/Heinrich_Zimmer_(Celticist)" target="_blank" rel="noopener">Heinrich Friedrich Zimmer</a>, Ph.D. Indology and Sanskrit, 1878, University of Tübingen.</li>
  <li><strong>His advisor:</strong> <a href="https://en.wikipedia.org/wiki/Rudolf_von_Roth" target="_blank" rel="noopener">Rudolf von Roth</a>, Ph.D. Semitic Linguistics, 1843, University of Tübingen.</li>
  <li><strong>His advisors:</strong> <a href="https://en.wikipedia.org/wiki/Heinrich_Ewald" target="_blank" rel="noopener">Georg Heinrich August Ewald</a>, Ph.D. Oriental Languages, 1823, University of Göttingen; and <a href="https://en.wikipedia.org/wiki/Ferdinand_Christian_Baur" target="_blank" rel="noopener">Ferdinand Christian Baur</a>, Theology, 1817, University of Tübingen.</li>
  <li><strong>His advisor:</strong> <a href="https://de.wikipedia.org/wiki/Ernst_Gottlieb_Bengel" target="_blank" rel="noopener">Ernst Gottlieb Bengel</a>, Theology, University of Tübingen.</li>
  <li><strong>His advisor:</strong> <a href="https://en.wikipedia.org/wiki/Gottlob_Christian_Storr" target="_blank" rel="noopener">Gottlob Christian Storr</a>, Theology, 1768, University of Tübingen.</li>
</ul>
""".strip(),
    },
    "bio": {
        "slug": "bio",
        "path": "/bio/",
        "title": "Formal Bio",
        "subtitle": "Speaker biography and career overview.",
        "content": """
<div class="bio-header-card">
  <img src="/images/ashwin.jpg" alt="Dr. Ashwin Ram" class="bio-portrait" />
  <div class="bio-lead">
    <p><strong>Dr. Ashwin Ram</strong> is <strong>Distinguished Engineer &amp; Senior Director of AI</strong> in the <a href="https://cloud.google.com/transform" target="_blank" rel="noopener">Office of the CTO</a> at <a href="https://cloud.google.com/" target="_blank" rel="noopener">Google Cloud</a>. He focuses on bringing <a href="https://ai.google/" target="_blank" rel="noopener">Google AI</a> to the world through deep, personalized engagement with the leadership of global enterprises to reimagine their businesses with conversational, multimodal, and agentic AI. He also partners closely with Google’s research and engineering teams to invent and scale new AI capabilities and patents that solve real-world customer problems.</p>
    <p>Prior to Google, Dr. Ram was Senior Manager of AI Science for Amazon Alexa, where he led cross-functional R&amp;D initiatives to create advanced conversational AI technologies for intelligent agents and founded the global university-facing <a href="https://www.amazon.science/alexa-prize" target="_blank" rel="noopener">Alexa Prize</a> competition.</p>
  </div>
</div>

<p>Before Amazon, Dr. Ram was Area Manager &amp; Chief Innovation Officer for Interactive Intelligence and Augmented Social Cognition at Xerox PARC, where he created PARC’s Digital Health program and led teams inventing AI behavior-change technologies for consumer health and wellness. Earlier, he was an Associate Professor in the <a href="https://www.cc.gatech.edu/people/ashwin-ram" target="_blank" rel="noopener">College of Computing at the Georgia Institute of Technology</a> and Director of Georgia Tech’s Cognitive Computing Lab, where he continues to hold an Adjunct Associate Professor appointment. He also held appointments in Cognitive Science and the School of Psychology at Georgia Tech, and as an Adjunct Professor of Math &amp; Computer Science at Emory University.</p>

<p>Dr. Ram received his B.Tech. in Electrical Engineering from the Indian Institute of Technology, Delhi (valedictorian and recipient of the President of India’s Gold Medal), his M.S. in Computer Science from the University of Illinois at Urbana-Champaign, and his Ph.D. from Yale University for his dissertation <em>“Question-Driven Understanding: An Integrated Theory of Story Understanding, Memory, and Learning.”</em> He has published two edited books, over 100 peer-reviewed scientific articles, and multiple granted patents in conversational agents, transactional AI, secure data exchange, and digital health.</p>

<p>A serial entrepreneur with a track record of translating research into commercial products, Dr. Ram has co-founded four startups: <strong>Inquus / OpenStudy</strong> (social learning network, acquired by Brainly in 2016), <strong>Enkia</strong> (enterprise AI and text analytics, acquired by Sentiment360 in 2010), <strong>Cobot Health</strong> (conversational health AI), and <strong>Ardext</strong> (electronic systems testing software).</p>

<p>He is an experienced international keynote speaker, TED speaker, and closet anthropologist who loves travel, people, and culture.</p>

<div class="profile-links-bar">
  <a class="btn-inline" href="https://www.linkedin.com/in/ashwinram/" target="_blank" rel="noopener">LinkedIn ↗</a>
  <a class="btn-inline" href="https://scholar.google.com/citations?user=CvC5sDIAAAAJ&amp;hl=en" target="_blank" rel="noopener">Google Scholar ↗</a>
  <a class="btn-inline" href="https://en.wikipedia.org/wiki/Ashwin_Ram" target="_blank" rel="noopener">Wikipedia ↗</a>
  <a class="btn-inline" href="https://patents.google.com/?inventor=Ashwin+Ram" target="_blank" rel="noopener">Google Patents ↗</a>
</div>
""".strip(),
    },
    "products": {
        "slug": "products",
        "path": "/products/",
        "title": "Products & Systems",
        "subtitle": "AI products, platforms, and research systems shipped across industry and academia.",
        "content": """
<div class="product-list">
  <div class="product-item">
    <div class="product-meta">Google Cloud · Office of the CTO · 2018–Present</div>
    <h3>Google Cloud AI &amp; Enterprise Transactional Agents</h3>
    <p>Leading enterprise AI strategy, next-generation conversational and high-accuracy transactional agents, low-latency voice-guided systems, and federated multi-enterprise agent architectures across Google Cloud—backed by granted patents (US12700400B2, US12244568B2) and deep executive co-innovation engagements worldwide.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Amazon Alexa · 2016–2018</div>
    <h3>Alexa, Let’s Chat &amp; The Alexa Prize</h3>
    <p>Conversational AI socialbots capable of conversing coherently and engagingly with millions of Alexa users on popular topics and news events, anchored by the annual university-facing Alexa Prize grand challenge.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Xerox PARC · 2011–2016</div>
    <h3>Fittle</h3>
    <p>A social and mobile behavior-change app engaging users in healthier lifestyles using cognitive and psychological principles of habit formation. Developed at PARC, launched on iOS and Android, and delivered to Xerox.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Inquus · Acquired by Brainly</div>
    <h3>OpenStudy</h3>
    <p>A global social learning network developed at Inquus and adopted by institutions including MIT OpenCourseWare—reaching over 500,000 registered learners across 180 countries and more than 3 million monthly unique visitors prior to its acquisition by Brainly.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech · Open Source</div>
    <h3>D2 (Darmok2)</h3>
    <p>Real-time case-based planning and learning system for complex dynamic environments and strategy games. Developed at Georgia Tech and open-sourced via SourceForge.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech &amp; Cobot Health</div>
    <h3>Cobot</h3>
    <p>Conversational AI platform and community website for consumer healthcare information access. Developed at Georgia Tech and licensed into the Cobot Health spinoff.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech &amp; Emory</div>
    <h3>CaseBook</h3>
    <p>Intelligent software supporting teachers and students in problem-based learning across undergraduate, high school, and middle school classrooms; deployed at Emory University and three Atlanta-area public schools.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Enkia · Delivered to GE Energy</div>
    <h3>CCAP</h3>
    <p>Case-based turbine diagnostics system developed at Enkia and delivered to GE Energy’s Monitoring &amp; Diagnostics Center.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Enkia · Delivered to SAIC</div>
    <h3>PEMS</h3>
    <p>Case-based network monitoring and troubleshooting system delivered to Science Applications International Corporation (SAIC).</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech</div>
    <h3>StatLady++</h3>
    <p>An intelligent tutoring system that builds lesson plans from an assessment of each student’s learning goals and adapts them dynamically during tutoring sessions.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech · Delivered to Yamaha</div>
    <h3>Pepe</h3>
    <p>A robotic system simulating the behaviors, emotional responses, and interactive dynamics of a companion pet, delivered to Yamaha.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Enkia · Delivered to Cox Enterprises</div>
    <h3>Search Orbit</h3>
    <p>Cognitive AI engine that infers user intent from web browsing behavior and personalizes search results dynamically.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech · Delivered to Army Research Labs</div>
    <h3>Beavis</h3>
    <p>Battlefield analysis system using AI and case-based reasoning to recognize strategies from multi-agent tactical scenarios and generate conceptual visualizations.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech · Delivered to DEC</div>
    <h3>WALTS</h3>
    <p>Multimedia AI system providing on-the-job decision support for human troubleshooters, delivered to Digital Equipment Corporation.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech · Licensed to Enkia</div>
    <h3>NICOLE</h3>
    <p>Next-generation case-based reasoning architecture uniting MOORE (opportunistic asynchronous memory), MPA (multiplan adaptation and merging), and TaskStorm (utility-based control).</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech</div>
    <h3>ISAAC</h3>
    <p>A creative natural language understanding system designed to read and interpret science fiction stories.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Georgia Tech</div>
    <h3>SINS</h3>
    <p>A multistrategy case-based and reinforcement learning system that continuously constructs and adapts its own environment model during autonomous robot navigation.</p>
  </div>
</div>
""".strip(),
    },
    "startups": {
        "slug": "startups",
        "path": "/startups/",
        "title": "Startups",
        "subtitle": "Four ventures spun out to connect AI research, product, and business.",
        "content": """
<div class="product-list">
  <div class="product-item">
    <div class="product-meta">Founded 2007 · Acquired by Brainly (June 2016)</div>
    <h3>Inquus — OpenStudy</h3>
    <p>Inquus created <strong>OpenStudy</strong>, a social learning network where students around the world connected to ask questions, help peers, and study together in real time. Spun out of Georgia Tech through its VentureLab incubator, Inquus was funded by Learn Capital, the National Science Foundation, the National Institutes of Health, the Gates and Hewlett Foundations, and the Georgia Research Alliance. OpenStudy reached over <strong>3 million unique visitors per month</strong> at the time of its acquisition by Brainly in June 2016.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Founded 1998 · Acquired by Sentiment360 (December 2010)</div>
    <h3>Enkia</h3>
    <p>Spun out of Georgia Tech in 1998, Enkia built intelligent software combining cognitive modeling and machine learning to solve complex enterprise information-analysis and social-media analytics problems. Customers included GE Energy, Cox Enterprises, SAIC, General Motors, and the U.S. Air Force. Enkia was acquired by Sentiment360 in December 2010.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Founded 2009 · Georgia Tech VentureLab</div>
    <h3>Cobot Health</h3>
    <p>Cobot Health commercialized conversational AI and community health-information technology licensed from Georgia Tech’s Cognitive Computing Lab, raising seed funding through VentureLab to make reliable medical information more accessible through natural dialogue.</p>
  </div>
  <div class="product-item">
    <div class="product-meta">Early Venture</div>
    <h3>Ardext</h3>
    <p>Co-founded to deliver intelligent software tools for testing and verifying electronic components and systems.</p>
  </div>
</div>
""".strip(),
    },
    "ccl-team": {
        "slug": "ccl-team",
        "path": "/ccl-team/",
        "title": "Students & Alumni",
        "subtitle": "Researchers, PhD and MS graduates, and visiting scholars of the Cognitive Computing Lab at Georgia Tech.",
        "content": students_list_html,
    },
}

# Build category and tag counts
cat_counts = {}
tag_counts = {}
for p in posts:
    for c in p["categories"]:
        cat_counts[c] = cat_counts.get(c, 0) + 1
    for t in p["tags"]:
        tag_counts[t] = tag_counts.get(t, 0) + 1

# Ensure all 117 files in public/papers are represented in papers_list
for fn in sorted(AVAILABLE_PAPERS):
    if fn not in papers_index:
        fpath = os.path.join(PAPERS_DIR, fn)
        papers_index[fn] = {
            "filename": fn,
            "url": f"/papers/{fn}",
            "title": fn,
            "year": 0,
            "date": "",
            "postPath": None,
            "postSlug": None,
            "categories": [],
            "sizeKb": round(os.path.getsize(fpath) / 1024),
            "converted": fn in LEGACY_PAPER_MAP.values(),
        }

papers_list = sorted(papers_index.values(), key=lambda x: (-x["year"], x["filename"]))

site_data = {
    "site": {
        "title": "Cognitive Computing",
        "subtitle": "A research blog by Ashwin Ram, PhD",
        "author": "Ashwin Ram, PhD",
        "role": "Distinguished Engineer & Senior Director of AI, Office of the CTO, Google Cloud",
        "secondaryRole": "Adjunct Associate Professor, Georgia Tech",
        "domain": "ashwinram.org",
        "stats": {
            "totalPosts": len(posts),
            "totalPapers": len(papers_list),
            "totalPatents": sum(1 for p in posts if p["kind"] == "patent"),
            "totalTalks": sum(1 for p in posts if "Talks" in p["categories"]),
            "totalAlumni": len(alumni_items),
        },
    },
    "categories": [
        {"name": k, "slug": slugify(k), "count": v}
        for k, v in sorted(cat_counts.items(), key=lambda x: (-x[1], x[0]))
    ],
    "tags": [
        {"name": k, "slug": slugify(k), "count": v}
        for k, v in sorted(tag_counts.items(), key=lambda x: (-x[1], x[0]))
    ],
    "pages": pages,
    "papers": papers_list,
    "posts": posts,
}

with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(site_data, f, ensure_ascii=False, separators=(",", ":"))

PUBLIC_API_PATH = os.path.join(os.path.dirname(PAPERS_DIR), "api", "site-data.json")
os.makedirs(os.path.dirname(PUBLIC_API_PATH), exist_ok=True)
with open(PUBLIC_API_PATH, "w", encoding="utf-8") as f:
    json.dump(site_data, f, ensure_ascii=False, separators=(",", ":"))

print(
    f"Built {OUT_PATH} and {PUBLIC_API_PATH}: {len(posts)} posts, {len(papers_list)} archived papers, "
    f"{len(pages)} pages, {len(alumni_items)} alumni, "
    f"size={os.path.getsize(OUT_PATH)/1024:.1f} KB"
)
