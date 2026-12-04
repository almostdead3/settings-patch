#!/usr/bin/env python3
"""Settings.apk: show a FIXED title / text / logo on the top account card (OPMemberPreference), ignoring the server reply.

 - title + second line come from card.txt in the current directory (line 1 = title, line 2 = text; the repo root)
 - logo comes from the APK file assets/janib_logo.png (the workflow adds it), loaded by com.opdbg.Card.avatar()
   and set on the avatar ImageView; if the asset is missing/unreadable the original code path runs unchanged
 - applies both when the card is drawn from cache (getMemberInfo) and when a server reply arrives (setViewData)
 - NEW tag, tap action and everything else stay as they are

Usage (from the repo root): python3 patch_card_fixed.py <decoded Settings dir>
"""
import sys, pathlib

root = pathlib.Path(sys.argv[1])
card = pathlib.Path("card.txt")
if not card.exists():
    sys.exit("card.txt not found in the current directory (line 1 = title, line 2 = text)")
lines = [l.strip() for l in card.read_text(encoding="utf-8").splitlines()]
lines += [""] * 2
title, content = lines[0], lines[1]
if not title:
    sys.exit("card.txt: first line (title) is empty")
for t in (title, content):
    if any(c in t for c in '"\\\n'):
        sys.exit('card.txt: please do not use " or \\ in the text')

hits = [d / "com/oneplus/settings/ui/OPMemberPreference.smali"
        for d in root.iterdir() if d.is_dir() and d.name.startswith("smali")]
hits = [p for p in hits if p.exists()]
if len(hits) != 1:
    sys.exit("expected exactly one OPMemberPreference.smali, found %d" % len(hits))
f = hits[0]
s = f.read_text(encoding="utf-8")
if "Lcom/opdbg/Card;" in s:
    print("already patched"); sys.exit(0)

def once(old, new):
    global s
    if s.count(old) != 1:
        sys.exit("anchor not found exactly once (%d): %r" % (s.count(old), old[:90]))
    s = s.replace(old, new)

T = 'const-string %s, "' + title + '"\n'
C = 'const-string %s, "' + content + '"\n'

# 1) getMemberInfo(): title (v1) and content (v2) read from preferences -> overwrite
once('    const-string v3, "member_title"\n\n    .line 124\n'
     '    invoke-interface {v0, v3, v1}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\n\n'
     '    move-result-object v1\n',
     '    const-string v3, "member_title"\n\n    .line 124\n'
     '    invoke-interface {v0, v3, v1}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\n\n'
     '    move-result-object v1\n\n    ' + T % "v1")
once('    invoke-interface {v0, v7, v2}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\n\n'
     '    move-result-object v2\n',
     '    invoke-interface {v0, v7, v2}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\n\n'
     '    move-result-object v2\n\n    ' + C % "v2")

# 2) setViewData(): title / content from the server map -> overwrite (v3 is the CharSequence passed to setText)
once('    invoke-interface {p1, v2}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;\n\n'
     '    move-result-object v3\n\n    check-cast v3, Ljava/lang/CharSequence;\n\n'
     '    invoke-virtual {v1, v3}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V\n',
     '    invoke-interface {p1, v2}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;\n\n'
     '    move-result-object v3\n\n    check-cast v3, Ljava/lang/CharSequence;\n\n    ' + T % "v3" + '\n'
     '    invoke-virtual {v1, v3}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V\n')
once('    const-string v3, "member_content"\n\n    .line 145\n'
     '    invoke-interface {p1, v3}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;\n\n'
     '    move-result-object v3\n\n    check-cast v3, Ljava/lang/CharSequence;\n\n',
     '    const-string v3, "member_content"\n\n    .line 145\n'
     '    invoke-interface {p1, v3}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;\n\n'
     '    move-result-object v3\n\n    check-cast v3, Ljava/lang/CharSequence;\n\n    ' + C % "v3" + '\n')

# 3) setAvatar(): try the local asset first
once('.method private setAvatar(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V\n    .locals 1\n',
     '.method private setAvatar(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V\n    .locals 3\n\n'
     '    iget-object v0, p0, Lcom/oneplus/settings/ui/OPMemberPreference;->mContext:Landroid/content/Context;\n\n'
     '    iget-object v1, p0, Lcom/oneplus/settings/ui/OPMemberPreference;->mIvAvatarBg:Lcom/oneplus/settings/ui/OPMemberImageView;\n\n'
     '    invoke-static {v0, v1}, Lcom/opdbg/Card;->avatar(Landroid/content/Context;Landroid/widget/ImageView;)Z\n\n'
     '    move-result v0\n\n    if-eqz v0, :opdbg_orig\n\n    return-void\n\n    :opdbg_orig\n')
f.write_text(s, encoding="utf-8")

CARD = '''.class public Lcom/opdbg/Card;
.super Ljava/lang/Object;
.source "Card.java"


.method public static avatar(Landroid/content/Context;Landroid/widget/ImageView;)Z
    .locals 4

    const/4 v0, 0x0

    if-eqz p0, :done

    if-eqz p1, :done

    :try_start
    invoke-virtual {p0}, Landroid/content/Context;->getAssets()Landroid/content/res/AssetManager;

    move-result-object v1

    const-string v2, "janib_logo.png"

    invoke-virtual {v1, v2}, Landroid/content/res/AssetManager;->open(Ljava/lang/String;)Ljava/io/InputStream;

    move-result-object v1

    invoke-static {v1}, Landroid/graphics/BitmapFactory;->decodeStream(Ljava/io/InputStream;)Landroid/graphics/Bitmap;

    move-result-object v2

    invoke-virtual {v1}, Ljava/io/InputStream;->close()V

    if-eqz v2, :done

    invoke-virtual {p1, v2}, Landroid/widget/ImageView;->setImageBitmap(Landroid/graphics/Bitmap;)V

    const/4 v0, 0x1
    :try_end
    .catch Ljava/lang/Throwable; {:try_start .. :try_end} :done

    :done
    return v0
.end method
'''
out = f.parents[4] / "com/opdbg/Card.smali"   # <smali dir>/com/opdbg/Card.smali
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(CARD, encoding="utf-8")
print("patched", f, "title=%r content=%r" % (title, content), "->", out)
