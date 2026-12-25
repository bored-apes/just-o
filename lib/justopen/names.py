"""The names people use for apps and websites. To teach o a new one, add a line here."""
import re

# App | Homebrew cask | other names | what it opens: p = projects, b = web pages
_APPS = """
Visual Studio Code | visual-studio-code | vsc code vscode vs visualstudio | p
Cursor | cursor | cur | p
Grok Build | grok-build-app | cursor cur | p
Zed | zed | | p
Windsurf | windsurf | ws | p
Devin | devin-desktop | windsurf ws | p
Sublime Text | sublime-text | subl sublime st | p
Xcode | | xc | p
Android Studio | android-studio | as studio | p
IntelliJ IDEA | intellij-idea | idea ij intellij | p
IntelliJ IDEA CE | intellij-idea-ce | idea ij intellij | p
PyCharm | pycharm | pyc charm | p
WebStorm | webstorm | wstorm | p
PhpStorm | phpstorm | pstorm | p
GoLand | goland | | p
Terminal | | term tty | p
iTerm | iterm2 | iterm2 it2 | p
Warp | warp | | p
Ghostty | ghostty | gty | p
Finder | | files explorer | p
Safari | | saf | b
Google Chrome | google-chrome | chrome gc chr | b
Firefox | firefox | ff fox | b
Arc | arc | | b
Dia | thebrowsercompany-dia | | b
Brave Browser | brave-browser | brave bb | b
Microsoft Edge | microsoft-edge | edge me | b
Opera | opera | | b
Vivaldi | vivaldi | | b
System Settings | | settings prefs preferences sysprefs ss |
App Store | | appstore store |
Activity Monitor | | activity taskmanager am |
Calculator | | calculator calcapp |
Calendar | | ical |
Messages | | imessage sms msg |
Notes | | notesapp |
Reminders | | todo |
Photos | | pics |
Preview | | prev |
QuickTime Player | | quicktime qt |
Microsoft Teams | microsoft-teams | teams mt msteams |
Microsoft Outlook | microsoft-outlook | outlook mo ol |
Microsoft Word | microsoft-word | word msword |
Microsoft Excel | microsoft-excel | excel xl |
Microsoft PowerPoint | microsoft-powerpoint | powerpoint ppt |
Microsoft OneNote | microsoft-onenote | onenote |
Slack | slack | slk |
Discord | discord | dc |
WhatsApp | whatsapp | wa wapp |
Telegram | telegram | tg tele |
Signal | signal | |
zoom.us | zoom | zoom |
Spotify | spotify | spot sp |
VLC | vlc | |
Docker | docker-desktop | dockerdesktop dkr |
Postman | postman | pm |
Insomnia | insomnia | |
Beekeeper Studio | beekeeper-studio | beekeeper bs bks |
TablePlus | tableplus | tp |
DBeaver | dbeaver-community | dbv |
MongoDB Compass | mongodb-compass | mongo compass |
GitHub Desktop | github | ghd |
Figma | figma | fig |
Notion | notion | |
Obsidian | obsidian | obsi |
OBS | obs | obsstudio |
Linear | linear | lin |
1Password | 1password | 1p onepassword |
Bitwarden | bitwarden | bw |
Raycast | raycast | ray |
Rectangle | rectangle | rect |
ChatGPT | chatgpt | gpt |
Claude | claude | cl |
Adobe Photoshop | adobe-creative-cloud | photoshop ps |
Adobe Illustrator | adobe-creative-cloud | illustrator ai |
Adobe Premiere Pro | adobe-creative-cloud | premiere pr |
Adobe After Effects | adobe-creative-cloud | aftereffects ae |
Blender | blender | |
Canva | canva | |
Steam | steam | |
"""

# Site | address | search address ({q} = your words) | other names
_SITES = """
YouTube | https://www.youtube.com | /results?search_query={q} | yt ytube
YouTube Music | https://music.youtube.com | /search?q={q} | ytm ytmusic
Google | https://www.google.com | /search?q={q} | goog
Google Images | https://images.google.com | https://www.google.com/search?udm=2&q={q} | images img
Google Maps | https://www.google.com/maps | /search/{q} | gmaps
Google Drive | https://drive.google.com | /drive/search?q={q} | drive gdrive
Google Docs | https://docs.google.com/document | | gdocs docs
Google Sheets | https://docs.google.com/spreadsheets | | gsheets sheets
Google Slides | https://docs.google.com/presentation | | gslides slides
Google Calendar | https://calendar.google.com | | gcal
Google Meet | https://meet.google.com | | meet gmeet
Google Photos | https://photos.google.com | /search/{q} | gphotos
Google Translate | https://translate.google.com | /?sl=auto&tl=en&text={q} | translate tr
Google News | https://news.google.com | /search?q={q} | news gnews
Google Cloud | https://console.cloud.google.com | | gcp
Gmail | https://mail.google.com | /mail/u/0/#search/{q} | gm
GitHub | https://github.com | /search?q={q} | gh ghub
GitLab | https://gitlab.com | /search?search={q} | gl
Bitbucket | https://bitbucket.org | |
Gist | https://gist.github.com | /search?q={q} | gists
Stack Overflow | https://stackoverflow.com | /search?q={q} | so sof
MDN | https://developer.mozilla.org | /en-US/search?q={q} | mozilla
npm | https://www.npmjs.com | /search?q={q} | npmjs
PyPI | https://pypi.org | /search/?q={q} | pip
crates.io | https://crates.io | /search?q={q} | crates cargo
Docker Hub | https://hub.docker.com | /search?q={q} | dhub
Homebrew | https://formulae.brew.sh | | formulae
Can I use | https://caniuse.com | /?search={q} | ciu
DevDocs | https://devdocs.io | /#q={q} |
Hugging Face | https://huggingface.co | /search/full-text?q={q} | hf
Kaggle | https://www.kaggle.com | /search?q={q} |
LeetCode | https://leetcode.com | /problemset/?search={q} | lc
Vercel | https://vercel.com | | vc
Netlify | https://app.netlify.com | |
Cloudflare | https://dash.cloudflare.com | | cf
AWS | https://console.aws.amazon.com | |
Azure | https://portal.azure.com | |
Firebase | https://console.firebase.google.com | | fbase
Supabase | https://supabase.com/dashboard | | sb
Hostinger | https://hpanel.hostinger.com | |
App Store Connect | https://appstoreconnect.apple.com | | asc
Play Console | https://play.google.com/console | |
Play Store | https://play.google.com/store | /search?q={q} | gplay playstore
ChatGPT | https://chatgpt.com | /?q={q} | gpt openai
Claude | https://claude.ai | /new?q={q} |
Gemini | https://gemini.google.com | | gem
Perplexity | https://www.perplexity.ai | /search?q={q} | pplx
Copilot | https://copilot.microsoft.com | |
DuckDuckGo | https://duckduckgo.com | /?q={q} | ddg duck
Bing | https://www.bing.com | /search?q={q} |
Wikipedia | https://en.wikipedia.org | /w/index.php?search={q} | wiki wp
Reddit | https://www.reddit.com | /search/?q={q} | rd
Hacker News | https://news.ycombinator.com | https://hn.algolia.com/?q={q} | hn ycombinator
Product Hunt | https://www.producthunt.com | /search?q={q} | ph
Medium | https://medium.com | /search?q={q} |
Dev.to | https://dev.to | /search?q={q} | devto
X | https://x.com | /search?q={q} | twitter tw
LinkedIn | https://www.linkedin.com | /search/results/all/?keywords={q} | li lnkd
Facebook | https://www.facebook.com | /search/top?q={q} | fb
Instagram | https://www.instagram.com | /explore/search/keyword/?q={q} | ig insta
Threads | https://www.threads.net | /search?q={q} |
TikTok | https://www.tiktok.com | /search?q={q} | tt
Pinterest | https://www.pinterest.com | /search/pins/?q={q} | pin
WhatsApp | https://web.whatsapp.com | | wa wapp whatsappweb
Telegram | https://web.telegram.org | | tg
Discord | https://discord.com/app | | dc
Slack | https://app.slack.com/client | | slk
Teams | https://teams.microsoft.com | | msteams
Outlook | https://outlook.office.com/mail | | owa
Office | https://www.office.com | | office365 m365
OneDrive | https://onedrive.live.com | | od
Zoom | https://app.zoom.us/wc | |
Notion | https://www.notion.so | |
Figma | https://www.figma.com/files | | fig
Canva | https://www.canva.com | /search?q={q} |
Dribbble | https://dribbble.com | /search/{q} |
Behance | https://www.behance.net | /search/projects?search={q} |
Unsplash | https://unsplash.com | /s/photos/{q} |
Trello | https://trello.com | /search?q={q} |
Linear | https://linear.app | | lin
Jira | https://home.atlassian.com | | atlassian confluence
Dropbox | https://www.dropbox.com/home | | dbx
iCloud | https://www.icloud.com | |
Spotify | https://open.spotify.com | /search/{q} | spot sp
SoundCloud | https://soundcloud.com | /search?q={q} | sc
Netflix | https://www.netflix.com | /search?q={q} | nf
Prime Video | https://www.primevideo.com | /search?phrase={q} | prime pv
Hotstar | https://www.hotstar.com | | jiohotstar
Twitch | https://www.twitch.tv | /search?term={q} |
IMDb | https://www.imdb.com | /find/?q={q} |
Amazon | https://www.amazon.com | /s?k={q} | amz
Amazon India | https://www.amazon.in | /s?k={q} | amzin
Flipkart | https://www.flipkart.com | /search?q={q} | fk
eBay | https://www.ebay.com | /sch/i.html?_nkw={q} |
TradingView | https://www.tradingview.com | | tv
Speedtest | https://fast.com | | fast
"""


def squash(text):
    """Letters and digits only, so "vs code", "VS-Code" and "vscode" are the same."""
    return re.sub(r"[\W_]+", "", text.lower())


NICKS, KINDS, CASKS, SITES = {"app": {}, "site": {}}, {}, {}, {}
for _line in _APPS.strip().splitlines():
    _name, _cask, _nicks, _kind = (c.strip() for c in _line.split("|"))
    NICKS["app"][_name] = {squash(_name), *_nicks.split()}
    KINDS[_name], CASKS[_name] = _kind, _cask
for _line in _SITES.strip().splitlines():
    _name, _home, _find, _nicks = (c.strip() for c in _line.split("|"))
    NICKS["site"][_name] = {squash(_name), *_nicks.split()}
    SITES[_name] = (_home, _home + _find if _find.startswith("/") else _find)


def nicknamed(kind, query, name):
    return kind in NICKS and squash(query) in NICKS[kind].get(name, ())


def find_site(query):
    return next((n for n in SITES if nicknamed("site", query, n)), None)


def known_app(query):
    """An app o knows by this name, installed or not."""
    return next((n for n in KINDS if nicknamed("app", query, n)), None)
