import os
import csv
import requests
import datetime
import networkx as nx
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

# =========================
# LOAD USERNAMES
# =========================
with open("usernames.txt", "r", encoding="utf-8") as f:
    BASE_USERNAMES = [x.strip() for x in f.readlines() if x.strip()]

# =========================
# PLATFORM CONFIG
# =========================
EVIDENCE_PLATFORMS = {
    "Twitter": "https://twitter.com/{}",
    "TikTok": "https://www.tiktok.com/@{}"
}

LEAD_PLATFORMS = {
    "Instagram": "https://www.instagram.com/{}/",
    "Facebook": "https://www.facebook.com/{}",
    "Reddit": "https://www.reddit.com/user/{}",
    "GitHub": "https://github.com/{}",
    "Telegram": "https://t.me/{}",
    "Linktree": "https://linktr.ee/{}",
    "LinkedIn": "https://www.linkedin.com/in/{}",
    "Tinder": "https://tinder.com/@{}",
    "Bumble": "https://bumble.com/{}",
    "Hinge": "https://hinge.co/{}",
    "PlentyOfFish": "https://www.pof.com/viewprofile.aspx?profile_id={}",
    "OkCupid": "https://www.okcupid.com/profile/{}",
    "Match": "https://www.match.com/profile/{}"
}

USERNAME_VARIANTS = [
    "{}",
    "{}_fx",
    "{}_crypto",
    "{}_official",
    "{}.invest"
]

# =========================
# OUTPUT SETUP
# =========================
OUTPUT_DIR = "osint_output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

TIMESTAMP = datetime.datetime.utcnow().isoformat()

# =========================
# HELPERS
# =========================
def check_url(url):
    try:
        r = requests.get(url, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        return r.status_code == 200
    except:
        return False

# =========================
# EVIDENCE COLLECTION
# =========================
evidence_rows = []
evidence_graph = nx.Graph()

for base in BASE_USERNAMES:
    for variant in USERNAME_VARIANTS:
        username = variant.format(base)

        for platform, url_template in EVIDENCE_PLATFORMS.items():
            url = url_template.format(username)
            if check_url(url):
                evidence_rows.append([
                    username,
                    platform,
                    url,
                    TIMESTAMP
                ])
                evidence_graph.add_node(username, platform=platform)
                evidence_graph.add_edge(base, username)

# =========================
# WRITE EVIDENCE CSV
# =========================
evidence_csv = os.path.join(OUTPUT_DIR, "osint_results.csv")
with open(evidence_csv, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["username", "platform", "url", "timestamp_utc"])
    writer.writerows(evidence_rows)

# =========================
# LEADS COLLECTION
# =========================
lead_rows = []
lead_graph = nx.Graph()

for base in BASE_USERNAMES:
    for variant in USERNAME_VARIANTS:
        username = variant.format(base)

        for platform, url_template in LEAD_PLATFORMS.items():
            url = url_template.format(username)
            if check_url(url):
                lead_rows.append([
                    username,
                    platform,
                    url,
                    "Username reuse",
                    "Medium"
                ])
                lead_graph.add_node(username, platform=platform)
                lead_graph.add_edge(base, username)

# =========================
# WRITE LEADS CSV
# =========================
lead_csv = os.path.join(OUTPUT_DIR, "lead_results.csv")
with open(lead_csv, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["username", "platform", "url", "lead_reason", "confidence"])
    writer.writerows(lead_rows)

# =========================
# GRAPH EXPORT
# =========================
def save_graph(graph_obj, path, title):
    if graph_obj.number_of_nodes() == 0:
        return
    plt.figure(figsize=(12, 12))
    pos = nx.spring_layout(graph_obj, seed=42)
    nx.draw(graph_obj, pos, with_labels=True, node_size=900, font_size=8)
    plt.title(title)
    plt.savefig(path)
    plt.close()

save_graph(
    evidence_graph,
    os.path.join(OUTPUT_DIR, "network_graph.png"),
    "Evidence Network (Court‑Safe)"
)

save_graph(
    lead_graph,
    os.path.join(OUTPUT_DIR, "lead_graph.png"),
    "Investigative Leads Network (Non‑Evidentiary)"
)

# =========================
# LAW ENFORCEMENT PDF
# =========================
pdf_path = os.path.join(OUTPUT_DIR, "osint_investigation_report.pdf")
c = canvas.Canvas(pdf_path, pagesize=LETTER)
width, height = LETTER

y = height - 50
c.setFont("Helvetica-Bold", 14)
c.drawString(50, y, "OSINT Investigation Summary Report")
y -= 30

c.setFont("Helvetica", 10)
c.drawString(50, y, f"Generated (UTC): {TIMESTAMP}")
y -= 20

c.drawString(50, y, "Scope of Investigation:")
y -= 15
c.drawString(60, y, "- Public OSINT collection only")
y -= 15
c.drawString(60, y, "- Evidence platforms: Twitter/X, TikTok")
y -= 25

c.drawString(50, y, "Findings:")
y -= 15

if not evidence_rows:
    c.drawString(60, y, "No publicly attributable evidence-level accounts identified.")
else:
    for row in evidence_rows:
        c.drawString(60, y, f"{row[1]} | {row[0]} | {row[2]}")
        y -= 12
        if y < 100:
            c.showPage()
            y = height - 50

y -= 20
c.drawString(50, y, "Disclaimer:")
y -= 15
c.drawString(
    60,
    y,
    "Additional platforms were scanned for investigative leads only and are excluded from evidentiary findings."
)

c.showPage()
c.save()

# =========================
# COMPLETE
# =========================
print("Scan complete.")
print(f"Evidence CSV: {evidence_csv}")
print(f"Leads CSV: {lead_csv}")
print(f"Graphs and PDF saved to: {OUTPUT_DIR}")
