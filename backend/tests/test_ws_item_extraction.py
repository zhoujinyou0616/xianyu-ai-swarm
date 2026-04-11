from xianyu_bridge.ws_connection import GoofishWSConnection, LiveToken


async def _noop(_message):
    return None


def _make_connection() -> GoofishWSConnection:
    return GoofishWSConnection(
        raw_cookie="unb=test-user",
        live_token=LiveToken(access_token="token", device_id="device"),
        seller_user_id="seller-1",
        on_message=_noop,
    )


def test_extract_item_id_from_reminder_url():
    connection = _make_connection()
    payload = {
        "1": {
            "10": {
                "reminderUrl": (
                    "https://www.goofish.com/im?spm=a21ybx.item.itemInfo.1"
                    "&itemId=1018703828771&sellerId=734100362"
                )
            }
        }
    }

    assert connection._extract_item_id_with_fallbacks(payload) == "1018703828771"


def test_extract_item_id_from_serialized_nested_payload():
    connection = _make_connection()
    payload = {
        "1": {
            "10": {
                "ext": {
                    "target": {
                        "itemId": "1016625938328",
                    }
                }
            }
        }
    }

    assert connection._extract_item_id_with_fallbacks(payload) == "1016625938328"
