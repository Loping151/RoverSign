import re

from core_kuro.api import add_token_web, code_login, finish_add_token, get_ck_and_devcode, page_login

from gsuid_core.sv import SL, SV, get_plugin_available_prefix
from gsuid_core.bot import Bot
from gsuid_core.models import Event

sv_login = SV("RoverSign登录", priority=6)


def _shared_prefix(ev: Event) -> bool:
    prefix = ev.raw_text.split(ev.command, 1)[0].strip()
    for name in ("XutheringWavesUID", "PGRUID"):
        if name in SL.plugins and SL.plugins[name].enabled:
            if prefix == get_plugin_available_prefix(name):
                return True
    return False


@sv_login.on_command(("登录", "登陆", "登入", "login", "dl"))
async def rover_login(bot: Bot, ev: Event):
    if _shared_prefix(ev):
        return
    text = re.sub(r"^(\d+)\s+(\d+)$", r"\1,\2", ev.text.strip())
    text = re.sub(r'["\s]+', "", text)
    text = text.replace("，", ",")
    if not text:
        return await page_login(bot, ev)
    return await code_login(bot, ev, text)


@sv_login.on_command(("添加CK", "添加ck", "添加Token", "添加token", "添加TOKEN"))
async def rover_add_token(bot: Bot, ev: Event):
    if _shared_prefix(ev):
        return
    if not ev.text.strip():
        return await add_token_web(bot, ev)
    token, did = get_ck_and_devcode(ev.text.replace("，", ","))
    if not token or (did and len(did) not in (32, 36, 40)):
        prefix = get_plugin_available_prefix("RoverSign")
        return await bot.send(f"格式错误，请私聊发送【{prefix}添加token token】或【{prefix}添加token token,did】")
    return await finish_add_token(bot, ev, token, did)
