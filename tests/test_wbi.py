"""WBI 签名算法的回归测试，用 bilibili-API-collect 文档里的已知向量。"""

from app.extractors.wbi import enc_wbi, get_mixin_key, keys_from_nav

# 文档示例
IMG_KEY = "7cd084941338484aae1ad9425b84077c"
SUB_KEY = "4932caff0ff746eab6f01bf08b70ac45"


def test_get_mixin_key_matches_doc():
    assert get_mixin_key(IMG_KEY + SUB_KEY) == "ea1db124af3c7062474693fa704f4ff8"


def test_enc_wbi_matches_doc():
    signed = enc_wbi(
        {"foo": "114", "bar": "514", "baz": 1919810},
        IMG_KEY,
        SUB_KEY,
        wts=1702204169,
    )
    assert str(signed["wts"]) == "1702204169"
    # md5("bar=514&baz=1919810&foo=114&wts=1702204169" + mixin_key)
    assert signed["w_rid"] == "6149fdadf571698ca7e6a567265cd0ee"


def test_keys_from_nav():
    img_key, sub_key = keys_from_nav(
        "https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad9425b84077c.png",
        "https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6f01bf08b70ac45.png",
    )
    assert img_key == IMG_KEY
    assert sub_key == SUB_KEY
