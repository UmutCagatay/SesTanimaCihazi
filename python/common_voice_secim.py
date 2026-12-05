"""Common Voice Turkce: konusmaci bazinda grup secimi.

Gruplar (bir konusmaci yalniz bir grupta; client_id ile):
  T  - ek konusma testi (egitime hic girmez)
  D  - dogrulama (telefondan calinip kaydedilir; egitime girmez)
  E  - egitim: E-dogrudan (hazirla.py'ye) + E-telefon (egitim kaydinda telefondan)
Uygun klip: validated, up > down, sikayet edilmis cumle degil, 2,5-8 sn.
Kadin olarak isaretli ve yas grubu genc/50+ olan konusmacilar her gruba
kotayla dagitilir, kalan rastgele. Sabit tohum -> ayni secim.

Kullanim: python common_voice_secim.py <cv-corpus-.../tr klasoru> <cikti.csv>
"""
import csv, random, sys, collections

TOHUM = 2026
SURE = (2.5, 8.0)
# grup: (konusmaci, kisi basi klip, kadin kotasi, genc/yasli kotasi)
GRUPLAR = [("T", 30, 6, 6, 4), ("D", 20, 3, 4, 3), ("E", 300, 2, 60, 40)]
E_TELEFON = 150          # E konusmacilarindan 1'er ek klip
YAS_OZEL = {"teens", "fifties", "sixties", "seventies", "eighties", "nineties"}

def oku(klasor):
    csv.field_size_limit(10**9)
    sure = {r["clip"]: float(r["duration[ms]"]) / 1000 for r in
            csv.DictReader(open(f"{klasor}/clip_durations.tsv", encoding="utf-8"), delimiter="\t")}
    sikayet = {r["sentence_id"] for r in csv.DictReader(
        open(f"{klasor}/reported.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)}
    kon = collections.defaultdict(list)
    bilgi = {}
    for r in csv.DictReader(open(f"{klasor}/validated.tsv", encoding="utf-8"),
                            delimiter="\t", quoting=csv.QUOTE_NONE):
        d = sure.get(r["path"], 0)
        if not (SURE[0] <= d <= SURE[1]): continue
        if int(r["up_votes"]) <= int(r["down_votes"]): continue
        if r["sentence_id"] in sikayet: continue
        kon[r["client_id"]].append((r["path"], d, r["sentence"]))
        b = bilgi.setdefault(r["client_id"], {"kadin": False, "yas": ""})
        if r["gender"] == "female_feminine": b["kadin"] = True
        if r["age"]: b["yas"] = r["age"]
    return kon, bilgi

def main():
    klasor, cikti = sys.argv[1], sys.argv[2]
    kon, bilgi = oku(klasor)
    rnd = random.Random(TOHUM)
    for c in kon: kon[c].sort()
    kalan = set(kon)
    secim = []
    for ad, n, k, kadin_k, yas_k in GRUPLAR:
        aday = sorted(c for c in kalan if len(kon[c]) >= k)
        kadin = [c for c in aday if bilgi[c]["kadin"]]
        yas = [c for c in aday if bilgi[c]["yas"] in YAS_OZEL and not bilgi[c]["kadin"]]
        rnd.shuffle(kadin); rnd.shuffle(yas)
        sec = kadin[:kadin_k] + yas[:yas_k]
        diger = [c for c in aday if c not in sec]
        rnd.shuffle(diger)
        sec += diger[:n - len(sec)]
        for c in sec:
            kalan.discard(c)
            klipler = kon[c][:]
            rnd.shuffle(klipler)
            for p, d, s in klipler[:k]:
                secim.append((ad if ad != "E" else "E_dogrudan", c, p, d, bilgi[c], s))
        if ad == "E":
            tel = [c for c in sec if len(kon[c]) >= k + 1]
            rnd.shuffle(tel)
            for c in tel[:E_TELEFON]:
                kullanilan = {x[2] for x in secim if x[1] == c}
                bos = [x for x in kon[c] if x[0] not in kullanilan]
                p, d, s = rnd.choice(bos)
                secim.append(("E_telefon", c, p, d, bilgi[c], s))
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["grup", "client_id", "dosya", "sure_sn", "kadin", "yas", "cumle"])
        for g, c, p, d, b, s in secim:
            w.writerow([g, c, p, f"{d:.2f}", int(b["kadin"]), b["yas"], s])
    oz = collections.defaultdict(lambda: [0, 0.0, set(), set(), set()])
    for g, c, p, d, b, s in secim:
        o = oz[g]; o[0] += 1; o[1] += d; o[2].add(c)
        if b["kadin"]: o[3].add(c)
        if b["yas"] in YAS_OZEL: o[4].add(c)
    for g, o in oz.items():
        print(f"{g:11s} klip {o[0]:4d}  {o[1]/60:5.1f} dk  konusmaci {len(o[2]):3d}  kadin {len(o[3]):3d}  genc/50+ {len(o[4]):3d}")
    gr = collections.defaultdict(set)
    for g, c, *_ in secim: gr[g.split("_")[0]].add(c)
    print("kesisim T-D", len(gr["T"] & gr["D"]), "T-E", len(gr["T"] & gr["E"]), "D-E", len(gr["D"] & gr["E"]))

if __name__ == "__main__":
    main()
