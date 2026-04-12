from xianyu_bridge.http_api import _load_customer_tags


def test_load_customer_tags_supports_chinese_delimiters() -> None:
    assert _load_customer_tags("重点客户，高意向；复购客户\n售后风险") == [
        "重点客户",
        "高意向",
        "复购客户",
        "售后风险",
    ]


def test_load_customer_tags_deduplicates_case_insensitively() -> None:
    assert _load_customer_tags("VIP, vip, 重点客户,重点客户") == [
        "VIP",
        "重点客户",
    ]
