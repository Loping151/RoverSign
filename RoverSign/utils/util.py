from datetime import datetime, timedelta


def get_today_date():
    today = datetime.now()
    return today.strftime("%Y-%m-%d")


def get_yesterday_date():
    yesterday = datetime.now() - timedelta(days=1)
    return yesterday.strftime("%Y-%m-%d")


def get_two_days_ago_date():
    two_days_ago = datetime.now() - timedelta(days=2)
    return two_days_ago.strftime("%Y-%m-%d")


def hide_uid(uid, user_pref: str = "") -> str:
    """user_pref: 该 uid 对应 WavesUser.hide_uid_self_value, 由 caller 传入。

    "on" 强制隐藏 / "off" 强制不隐藏 / "" 跟随全局 HideUid。
    """
    from ..roversign_config.roversign_config import RoverSignConfig

    uid_str = str(uid) if uid is not None else ""
    if user_pref == "off":
        return uid_str
    if user_pref != "on":
        if not RoverSignConfig.get_config("HideUid").data:
            return uid_str
    if len(uid_str) < 2:
        return uid_str
    return uid_str[:2] + "*" * 4 + uid_str[-2:]


async def get_hide_uid_pref(uid: str, user_id: str, bot_id: str, game_id=None) -> str:
    """读 WavesUser.hide_uid_self_value, 没绑定就回空 (走全局 HideUid)。"""

    from core_kuro.api import WavesUser

    try:
        user = await WavesUser.select_waves_user(
            uid,
            user_id,
            bot_id,
            game_id=game_id,
        )
        return user.hide_uid_self_value if user else ""
    except Exception:
        return ""
