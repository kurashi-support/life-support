"""12/08 追加機能のテスト: 入れ先を覚える・よく買う物・数と単位・使った・少ない→買い物リスト・検索・期限が目安のお知らせ"""
import sys, json, pathlib, datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
src = open(pathlib.Path(__file__).resolve().parent / "smoke_test.py", encoding="utf-8").read().split("def run(p):")[0]
import types; T = types.SimpleNamespace(); _ns = {"__file__": str(pathlib.Path(__file__).resolve().parent / "smoke_test.py")}; exec(src, _ns); T.__dict__.update(_ns)
from playwright.sync_api import sync_playwright
ok_all = []
def chk(n, c, d=""):
    ok_all.append(bool(c)); print(("合格  " if c else "不合格") + " - " + n + ("  [" + str(d) + "]" if d != "" else ""))

with sync_playwright() as p:
    b, pg, errs = T.new(p); t = T.today(pg); b.close()
    d = datetime.date.fromisoformat(t); fut = lambda n: (d + datetime.timedelta(n)).isoformat()
    # 1 数つき食材を追加 → 使った
    b, pg, errs = T.new(p); pg.click('.tab[data-t="meal"]')
    pg.fill('#frName', '卵'); pg.fill('#frQty', '10'); pg.select_option('#frUnit', 'パック'); pg.click('#frForm button.btn'); pg.wait_for_timeout(100)
    f = T.S(pg)["fridge"][0]
    chk("数: 食材に数と単位を入れて追加できる", f.get("qty") == 10 and f.get("unit") == "パック" and f.get("q0") == 10, f)
    pg.click('#fridge button[data-a="fuse"]'); pg.wait_for_timeout(100)
    chk("使った: 数が1つ減る", T.S(pg)["fridge"][0]["qty"] == 9)
    chk("数: 残りが画面に出る", "9パック" in pg.inner_text('#fridge'))
    pg.fill('#frName', '牛乳'); pg.click('#frForm button.btn'); pg.wait_for_timeout(100)
    pg.click('#fridge li:has-text("牛乳") button[data-a="fuse"]'); pg.wait_for_timeout(100)
    chk("使い切った: 数のない食材は、消える", all(x["name"] != "牛乳" for x in T.S(pg)["fridge"]))
    pg.fill('#frName', '数なし'); pg.fill('#frQty', '0'); pg.click('#frForm button.btn'); pg.wait_for_timeout(100)
    chk("入力の検証: 数が0は、受け付けない", all(x["name"] != "数なし" for x in T.S(pg)["fridge"]))
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 2 日用品: 数・少ない→買い物リスト
    b, pg, errs = T.new(p); pg.click('.tab[data-t="shop"]')
    pg.fill('#stName', 'ティッシュ'); pg.fill('#stQty', '3'); pg.fill('#stMin', '1'); pg.click('#stockForm button.btn'); pg.wait_for_timeout(100)
    k = T.S(pg)["stock"][0]; chk("日用品: 残り数と「少ない」の数を決められる", k.get("qty") == 3 and k.get("min") == 1, k)
    pg.click('#stockList button[data-a="stuse1"]'); pg.click('#stockList button[data-a="stuse1"]'); pg.wait_for_timeout(100)
    s = T.S(pg); chk("日用品: 使うと減る", s["stock"][0]["qty"] == 1)
    chk("日用品: 「少ない」になると、買い物リストに自動で入る", any(x["name"] == "ティッシュ" and not x["bought"] for x in s["shop"]), s["shop"])
    chk("日用品: 少ない表示が出る", "少なくなりました" in pg.inner_text('#stockList'))
    pg.click('#stockList button[data-a="stbuy"]'); pg.wait_for_timeout(100)
    chk("日用品: 買うと、最初の数だけ増える(1 → 4)", T.S(pg)["stock"][0]["qty"] == 4, T.S(pg)["stock"][0])
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 3 入れ先を覚える + よく買う物
    state = T.st()
    b, pg, errs = T.new(p, state, fb=None)
    pg.evaluate("""()=>{}""")
    b.close()
    # learn を直接データに持たせて、レシート読み取り結果に反映されるか(簡易読み取り=テキスト貼り付けは使わず、画面の登録処理を通す)
    ln = {"牛乳": {"n": "牛乳", "k": "食材", "c": 3}, "シャンプー": {"n": "シャンプー", "k": "日用品", "c": 2}, "カタアゲペッパービッグ": {"n": "ポテチ", "k": "なし", "c": 1}, "ポテチ": {"n": "ポテチ", "k": "なし", "c": 1}}
    b, pg, errs = T.new(p, T.st(learn=ln)); pg.click('.tab[data-t="shop"]'); pg.wait_for_timeout(100)
    txt = pg.inner_text('#favBox')
    chk("よく買う物: 覚えた品物が、買い物タブに出る(入れ先が「入れない」は出ない)", "牛乳" in txt and "シャンプー" in txt and "ポテチ" not in txt, txt.replace("\n", " ")[:80])
    pg.click('#favBox button[data-name="牛乳"]'); pg.click('#favBox button[data-name="シャンプー"]'); pg.wait_for_timeout(150)
    s = T.S(pg)
    chk("レシートなし: 1タップで、冷蔵庫(牛乳)と日用品(シャンプー)に入る", any(f["name"] == "牛乳" for f in s["fridge"]) and any(k["name"] == "シャンプー" for k in s["stock"]), [f["name"] for f in s["fridge"]])
    chk("覚える: 使った回数が増える", s["learn"]["牛乳"]["c"] == 4, s["learn"].get("牛乳"))
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 4 レシート登録で覚える → 次のレシートで使う(AIのスタブを使う)
    fb = {"user": None, "cloud": {}, "calls": [], "resp": {"store": "店", "total": 300, "subtotal": 300, "taxIncluded": True, "items": [{"name": "ヨーグルトXL", "price": 150, "kind": "食材"}, {"name": "謎の袋", "price": 150, "kind": "なし"}]}}
    # 簡易: 登録処理を直接呼べないので、画面で品物を足して登録する
    b, pg, errs = T.new(p); pg.click('.tab[data-t="money"]'); pg.wait_for_timeout(100)
    vis = pg.is_visible('#rcAdd')
    chk("画面: レシート登録の画面がある", vis or pg.locator('#rcAdd').count() == 1)
    b.close()

    # 4b 手入力で登録 → 覚える
    b, pg, errs = T.new(p); pg.click('.tab[data-t="money"]'); pg.click('#rcManual'); pg.click('#rcNew')
    pg.fill('input[data-n="0"]', 'ヨーグルトXL'); pg.select_option('select[data-k="0"]', '食材'); pg.fill('input[data-p="0"]', '150'); pg.fill('#rcTotal', '150'); pg.click('#rcAdd'); pg.wait_for_timeout(200)
    s = T.S(pg); chk("覚える: レシートを登録すると、品物の入れ先を覚える", s["learn"].get("ヨーグルトXL", {}).get("k") == "食材", s["learn"]); b.close()
    # 4c 覚えた名前・入れ先が、次の読み取り結果に使われる(AIの代用品)
    from PIL import Image
    Image.new("RGB", (40, 40), "white").save(T.TMP / "r2.png")
    resp = {"store": "店", "total": 300, "subtotal": 300, "taxIncluded": True, "items": [{"name": "謎の袋", "price": 150, "kind": ""}, {"name": "ほかの品", "price": 150, "kind": ""}]}
    ln = {"謎の袋": {"n": "ヨーグルト", "k": "食材", "c": 2}, "ヨーグルト": {"n": "ヨーグルト", "k": "食材", "c": 2}}
    b, pg, errs = T.new(p, T.st(learn=ln), ls={"ls_ai_ok": "1"}, fb={"user": None, "cloud": {}, "calls": [], "resp": resp})
    if pg.is_visible('#guestBtn'): pg.click('#guestBtn')
    pg.click('.tab[data-t="money"]'); pg.set_input_files('#rcFile', str(T.TMP / "r2.png")); pg.wait_for_timeout(1500)
    names = pg.evaluate("[...document.querySelectorAll('#rcItems input[data-n]')].map(i=>i.value)"); kinds = pg.evaluate("[...document.querySelectorAll('#rcItems select[data-k]')].map(i=>i.value)")
    chk("覚える: 直した名前と入れ先が、次の読み取り結果に、自動で入る", names[0] == "ヨーグルト" and kinds[0] == "食材", [names, kinds])
    chk("覚える: 画面で知らせる", "前に直した" in pg.inner_text('#rcMsg'), pg.inner_text('#rcMsg')[:50])
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 4d レシートの数の自動入力
    resp = {"store": "店", "total": 600, "subtotal": 600, "taxIncluded": True, "items": [{"name": "卵 10個", "price": 300, "qty": 2, "kind": "食材"}, {"name": "シャンプー", "price": 300, "qty": 3, "kind": "日用品"}]}
    b, pg, errs = T.new(p, T.st(), ls={"ls_ai_ok": "1"}, fb={"user": None, "cloud": {}, "calls": [], "resp": resp})
    if pg.is_visible('#guestBtn'): pg.click('#guestBtn')
    pg.click('.tab[data-t="money"]'); pg.set_input_files('#rcFile', str(T.TMP / "r2.png")); pg.wait_for_timeout(1500)
    qs = pg.evaluate("[...document.querySelectorAll('#rcItems input[data-q]')].map(i=>i.value)")
    chk("レシート数: 読み取り結果に数が入る", qs == ["2", "3"], qs)
    pg.click('#rcAdd'); pg.wait_for_timeout(300); s = T.S(pg)
    fe = [x for x in s["fridge"] if "卵" in x["name"]]; st_ = [x for x in s["stock"] if "シャンプー" in x["name"]]
    chk("レシート数: 冷蔵庫に数2で入る", fe and fe[0].get("qty") == 2, s["fridge"])
    chk("レシート数: 日用品に数3で入り、すぐ「少ない」にならない", st_ and st_[0].get("qty") == 3 and st_[0].get("min", 0) == 0, s["stock"])
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 5 検索・絞り込み(9品以上)
    fr = [{"id": "f%d" % i, "name": "食材%d" % i, "exp": fut(i), "est": True} for i in range(12)]
    b, pg, errs = T.new(p, T.st(fridge=fr)); pg.click('.tab[data-t="meal"]'); pg.wait_for_timeout(100)
    chk("検索: 9品以上だと、検索欄が出る", pg.is_visible('#frFind'))
    pg.fill('#frFind', '食材1'); pg.wait_for_timeout(100)
    n = pg.locator('#fridge li').count(); chk("検索: 名前で絞り込める(食材1, 食材10, 食材11)", n == 3, n)
    pg.fill('#frFind', ''); pg.click('#frNear'); pg.wait_for_timeout(100)
    n = pg.locator('#fridge li').count(); chk("絞り込み: 期限が近い(3日以内)だけ", n == 4, n)
    chk("件数が出る", "4 / 12" in pg.inner_text('#frCount'), pg.inner_text('#frCount'))
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 6 まとめて使った
    fr2 = [{"id": "a", "name": "卵", "exp": fut(5), "est": True, "qty": 6, "q0": 6, "unit": "個"}, {"id": "b", "name": "ヨーグルト", "exp": fut(5), "est": True}]
    b, pg, errs = T.new(p, T.st(fridge=fr2)); pg.click('.tab[data-t="meal"]'); pg.click('#frSelBtn'); pg.click('#fridge button[data-id="a"]'); pg.click('#fridge button[data-id="b"]'); pg.click('#frUse'); pg.wait_for_timeout(150)
    fs = T.S(pg)["fridge"]
    chk("まとめて使った: 数あり=1つ減る、数なし=使い切り", len(fs) == 1 and fs[0]["name"] == "卵" and fs[0]["qty"] == 5, fs)
    chk("JSエラーなし", not errs, errs[:1] or ""); b.close()
    # 7 期限が「目安」のお知らせ(ホーム)
    b, pg, errs = T.new(p, T.st(fridge=[{"id": "a", "name": "卵", "exp": fut(5), "est": True}])); pg.wait_for_timeout(200)
    chk("お知らせ: 期限が「目安」のままの食材を、ホームで知らせる", "目安」のまま" in pg.inner_text('#assistCard'), pg.inner_text('#assistCard')[:60].replace("\n", " "))
    pg.click('.tab[data-t="meal"]'); pg.click('#fridge button[data-a="fedit"]'); pg.wait_for_timeout(100)
    T.dlgfill(pg, "e", fut(9)); T.dlgbtn(pg, "保存"); pg.wait_for_timeout(100)
    f = T.S(pg)["fridge"][0]; chk("直す: 期限を入れると、「目安」ではなくなる", f["exp"] == fut(9) and f["est"] is False, f)
    b.close()
print("\n合格 %d / %d" % (sum(ok_all), len(ok_all))); sys.exit(0 if all(ok_all) else 1)
