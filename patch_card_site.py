#!/usr/bin/env python3
"""Settings.apk: the top account card is filled from a small JSON file on your GitHub Pages site instead of the OnePlus gateway.

 - OPMemberController.onResume(): no OnePlus account SDK / oauth round trip any more, it just calls getData("")
 - OPMemberController.getData(): the final POST to gateway.oneplus.{net,cn} becomes a plain GET of CARD_URL
   (new method OPOkHttpUtils.getDataAsyn)
 - success(): the avatar link gets "?v=<benefitVersion>" appended, so raising benefitVersion in card.json also makes Settings
   load a replaced logo (the image cache is keyed by link) - no rebuild needed
 - Everything else stays: the reply is read by the existing success() (ret == "1", data.title / content / avatar / icon /
   benefitVersion), stored in Settings' preferences (that is the offline cache) and drawn by OPMemberPreference;
   the avatar is loaded by the existing Glide code (its disk cache keeps it offline).

Usage: python3 patch_card_site.py <decoded Settings dir, or the smali root that holds com/oneplus/settings> [card.json URL]
(without a URL: https://almostdead3.github.io/op-card-site/card.json)
"""
import sys, re, pathlib

root = pathlib.Path(sys.argv[1])
if (root / "smali_classes2").is_dir():          # a whole decoded Settings dir (GitHub workflow) -> use its classes2 smali
    root = root / "smali_classes2"
url = sys.argv[2] if len(sys.argv) > 2 else "https://almostdead3.github.io/op-card-site/card.json"
if not url.startswith("https://") or any(c in url for c in '"\\\n '):
    sys.exit("bad URL: %r" % url)

ctl = root / "com/oneplus/settings/OPMemberController.smali"
http = root / "com/oneplus/settings/utils/OPOkHttpUtils.smali"
for f in (ctl, http):
    if not f.exists():
        sys.exit("not found: %s" % f)
c = ctl.read_text(encoding="utf-8")
h = http.read_text(encoding="utf-8")
if "getDataAsyn" in c or "getDataAsyn" in h:
    print("already patched"); sys.exit(0)

# 1) getData(): POST to the gateway -> GET of the card file
old = "    invoke-virtual {p1, v0, v4, p0}, Lcom/oneplus/settings/utils/OPOkHttpUtils;->postDataAsyn(Ljava/lang/String;Ljava/util/Map;Lcom/oneplus/settings/utils/OPOkHttpUtils$NetCall;)V\n"
m = re.search(r"\.method private getData\(Ljava/lang/String;\)V.*?\.end method", c, re.S)
if not m or m.group(0).count(old) != 1:
    sys.exit("getData: gateway call not found exactly once - wrong Settings.apk?")
body = m.group(0)
new = ('    const-string v0, "%s"\n\n' % url +
       "    invoke-virtual {p1, v0, v4, p0}, Lcom/oneplus/settings/utils/OPOkHttpUtils;->getDataAsyn(Ljava/lang/String;Ljava/util/Map;Lcom/oneplus/settings/utils/OPOkHttpUtils$NetCall;)V\n")
c = c.replace(body, body.replace(old, new))

# 2) onResume(): skip the OnePlus account SDK, fetch the card directly
m = re.search(r"\.method public onResume\(\)V.*?\.end method", c, re.S)
if not m:
    sys.exit("onResume not found")
body = m.group(0)
pat = re.compile(r"    iget-object v0, p0, Lcom/oneplus/settings/OPMemberController;->mContext:Landroid/content/Context;\n\n"
                 r"    invoke-virtual \{v0\}, Landroid/content/Context;->getApplicationContext\(\)Landroid/content/Context;\n.*?"
                 r"Lcom/oneplus/accountsdk/auth/OPAuth;->getAuthToken\([^)]*\)V\n", re.S)
if len(pat.findall(body)) != 1:
    sys.exit("onResume: getAuthToken block not found exactly once - wrong Settings.apk?")
nb = pat.sub('    const-string v0, ""\n\n    invoke-direct {p0, v0}, Lcom/oneplus/settings/OPMemberController;->getData(Ljava/lang/String;)V\n', body)
c = c.replace(body, nb)

# 2b) success(): avatar link + "?v=" + benefitVersion (cache buster for a replaced logo)
m = re.search(r"\.method public success\(Lokhttp3/Call;Lokhttp3/Response;\)V.*?\.end method", c, re.S)
if not m:
    sys.exit("success() not found")
body = m.group(0)
rx = re.compile(r"(?P<lab>[ \t]*:goto_\d+\n)(?P<mid>(?:[ \t]*(?:\.line \d+)?\n)*)(?P<ins>[ \t]*new-instance v4, Ljava/util/HashMap;\n)")
if len(rx.findall(body)) != 1:
    i = body.find("Ljava/util/HashMap;")
    sys.stderr.write("success(): label + new HashMap not found exactly once (%d). Text around it:\n%s\n"
                     % (len(rx.findall(body)), repr(body[max(0, i - 400):i + 120])))
    sys.exit("success(): anchor not found exactly once - wrong Settings.apk?")
add = ("    invoke-static {v1}, Landroid/text/TextUtils;->isEmpty(Ljava/lang/CharSequence;)Z\n\n"
       "    move-result v4\n\n"
       "    if-nez v4, :card_noavatar\n\n"
       "    new-instance v4, Ljava/lang/StringBuilder;\n\n"
       "    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V\n\n"
       "    invoke-virtual {v4, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n\n"
       '    const-string v5, "?v="\n\n'
       "    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n\n"
       "    invoke-virtual {v4, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n\n"
       "    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;\n\n"
       "    move-result-object v1\n\n"
       "    :card_noavatar\n")
c = c.replace(body, rx.sub(lambda g: g.group("lab") + add + g.group("mid") + g.group("ins"), body))
ctl.write_text(c, encoding="utf-8")

# 3) OPOkHttpUtils: plain GET with the same callback wrapper as postDataAsyn
h = h.rstrip("\n") + '''

.method public getDataAsyn(Ljava/lang/String;Ljava/util/Map;Lcom/oneplus/settings/utils/OPOkHttpUtils$NetCall;)V
    .locals 1
    .annotation system Ldalvik/annotation/Signature;
        value = {
            "(",
            "Ljava/lang/String;",
            "Ljava/util/Map<",
            "Ljava/lang/String;",
            "Ljava/lang/String;",
            ">;",
            "Lcom/oneplus/settings/utils/OPOkHttpUtils$NetCall;",
            ")V"
        }
    .end annotation

    new-instance v0, Lokhttp3/Request$Builder;

    invoke-direct {v0}, Lokhttp3/Request$Builder;-><init>()V

    invoke-virtual {v0, p1}, Lokhttp3/Request$Builder;->url(Ljava/lang/String;)Lokhttp3/Request$Builder;

    invoke-virtual {v0}, Lokhttp3/Request$Builder;->build()Lokhttp3/Request;

    move-result-object p1

    iget-object p2, p0, Lcom/oneplus/settings/utils/OPOkHttpUtils;->mOkHttpClient:Lokhttp3/OkHttpClient;

    invoke-virtual {p2, p1}, Lokhttp3/OkHttpClient;->newCall(Lokhttp3/Request;)Lokhttp3/Call;

    move-result-object p1

    new-instance p2, Lcom/oneplus/settings/utils/OPOkHttpUtils$1;

    invoke-direct {p2, p0, p3}, Lcom/oneplus/settings/utils/OPOkHttpUtils$1;-><init>(Lcom/oneplus/settings/utils/OPOkHttpUtils;Lcom/oneplus/settings/utils/OPOkHttpUtils$NetCall;)V

    invoke-interface {p1, p2}, Lokhttp3/Call;->enqueue(Lokhttp3/Callback;)V

    return-void
.end method
'''
http.write_text(h, encoding="utf-8")
print("patched", ctl.name, http.name, "->", url)
