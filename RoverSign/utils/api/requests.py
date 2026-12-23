from typing import Union, ClassVar, Optional
from datetime import datetime
from contextlib import asynccontextmanager
from contextvars import ContextVar

from aiohttp import (
    TCPConnector,
    ClientSession,
)
from core_kuro.api import KURO_VERSION, KuroApi, WavesUser, KuroApiResp, timed_async_cache
from core_kuro.api import get_base_header as get_kuro_header

from gsuid_core.logger import logger

from ..api.api import (
    LIKE_URL,
    MAIN_URL,
    SERVER_ID,
    SHARE_URL,
    SIGNIN_URL,
    PGR_GAME_ID,
    REFRESH_URL,
    SIGN_IN_URL,
    GET_TASK_URL,
    SERVER_ID_NET,
    WAVES_GAME_ID,
    FORUM_LIST_URL,
    MR_REFRESH_URL,
    POST_DETAIL_URL,
    SIGNIN_TASK_LIST_URL,
    get_local_proxy_url,
    get_need_proxy_func,
)

_shared_session: ContextVar[Optional[ClientSession]] = ContextVar(
    "roversign_shared_session", default=None
)


async def get_base_header():
    header = await get_kuro_header()
    header["version"] = KURO_VERSION  # getPostDetail 需要版本号
    return header


class RoverResp(KuroApiResp):
    notify_master: ClassVar[bool] = False


class RoverRequest(KuroApi):
    resp_model = RoverResp
    renew_bat = False

    def _proxy(self, caller: str):
        funcs = get_need_proxy_func()
        if "all" in funcs or caller in funcs:
            return get_local_proxy_url()

    def _url(self, url: str) -> str:
        return url.replace("https://api.kurobbs.com/", MAIN_URL.rstrip("/") + "/", 1)

    async def get_session(self, proxy=None):
        client = _shared_session.get()
        if client and not client.closed:
            return client
        return await super().get_session(proxy)

    @asynccontextmanager
    async def session_scope(self):
        """作用域内的请求复用同一个连接"""
        async with ClientSession(
            connector=TCPConnector(verify_ssl=self.ssl_verify)
        ) as client:
            token = _shared_session.set(client)
            try:
                yield client
            finally:
                _shared_session.reset(token)

    def get_server_id(
        self,
        roleId: str,
        serverId: Optional[str] = None,
        game_id: int = WAVES_GAME_ID,
    ) -> str:
        if serverId:
            return serverId
        if game_id == WAVES_GAME_ID:
            if self.is_net(roleId):
                return SERVER_ID_NET
            return SERVER_ID
        return ""


    async def get_self_ck(
        self, uid: str, user_id: str, bot_id: str, game_id: int = WAVES_GAME_ID
    ) -> Optional[str]:
        # 返回空串 表示绑定已失效
        waves_user = await WavesUser.select_waves_user(uid, user_id, bot_id, game_id=game_id)
        if not waves_user or not waves_user.cookie:
            return ""

        if waves_user.status == "无效":
            return ""

        data = await self.login_log(uid, waves_user.cookie, game_id=game_id)
        if not data.success:
            await data.mark_cookie_invalid(uid, waves_user.cookie)
            return ""

        data = await self.refresh_data(uid, waves_user.cookie, game_id=game_id)
        if not data.success:
            if data.is_bat_token_invalid:
                await self.refresh_bat_token(waves_user)
                return waves_user.cookie
            await data.mark_cookie_invalid(uid, waves_user.cookie)
            return ""

        return waves_user.cookie

    async def get_self_waves_ck(
        self, uid: str, user_id: str, bot_id: str
    ) -> Optional[str]:
        return await self.get_self_ck(uid, user_id, bot_id, game_id=WAVES_GAME_ID)

    async def refresh_data(
        self,
        roleId: str,
        token: str,
        serverId: Optional[str] = None,
        game_id: int = WAVES_GAME_ID,
    ):
        """刷新数据"""
        if game_id == PGR_GAME_ID:
            # 战双没有对应的 aki refresh 接口，直接跳过
            return KuroApiResp.ok(True)
        header = await get_base_header()
        used_headers = await self.get_used_headers(cookie=token, uid=roleId, game_id=game_id)
        header.update(used_headers)
        data = {
            "gameId": game_id,
            "serverId": self.get_server_id(roleId, serverId, game_id=game_id),
            "roleId": roleId,
        }
        return await self._waves_request(REFRESH_URL, "POST", header, data=data)


    async def get_daily_info(
        self, roleId: str, token: str, gameId: Union[str, int] = WAVES_GAME_ID
    ):
        """每日"""
        header = await get_base_header()
        used_headers = await self.get_used_headers(cookie=token, uid=roleId, game_id=gameId)
        header.update(used_headers)
        data = {
            "type": "1",
            "sizeType": "2",
            "gameId": gameId,
            "serverId": self.get_server_id(roleId, game_id=gameId),
            "roleId": roleId,
        }
        return await self._waves_request(
            MR_REFRESH_URL,
            "POST",
            header,
            data=data,
        )

    async def sign_in(
        self, roleId: str, token: str, gameId: int = WAVES_GAME_ID, serverId: Optional[str] = None
    ):
        """游戏签到"""
        header = await get_base_header()
        used_headers = await self.get_used_headers(
            cookie=token, uid=roleId, needToken=True, game_id=gameId
        )
        header.update(used_headers)
        header.update({"devcode": ""})
        data = {
            "gameId": gameId,
            "serverId": serverId or SERVER_ID,
            "roleId": roleId,
            "reqMonth": f"{datetime.now().month:02}",
        }
        return await self._waves_request(SIGNIN_URL, "POST", header, data=data)

    async def sign_in_task_list(
        self, roleId: str, token: str, gameId: int = WAVES_GAME_ID, serverId: Optional[str] = None
    ):
        """游戏签到任务列表"""
        header = await get_base_header()
        used_headers = await self.get_used_headers(
            cookie=token, uid=roleId, needToken=True, game_id=gameId
        )
        header.update(used_headers)
        header.update({"devcode": ""})
        data = {
            "gameId": gameId,
            "serverId": serverId or SERVER_ID,
            "roleId": roleId,
        }
        return await self._waves_request(
            SIGNIN_TASK_LIST_URL, "POST", header, data=data
        )


    async def get_task(self, token: str, roleId: str):
        try:
            header = await get_base_header()
            used_headers = await self.get_used_headers(
                cookie=token, uid=roleId, needToken=True, game_id=None
            )
            header.update(used_headers)
            data = {"gameId": "0"}
            return await self._waves_request(GET_TASK_URL, "POST", header, data=data)
        except Exception as e:
            logger.exception("get_task", e)

    @timed_async_cache(
        3600,
        lambda x: x and isinstance(x, dict) and x.get("code") == 200,
    )
    async def get_form_list(self, token: str):
        try:
            header = await get_base_header()
            used_headers = await self.get_used_headers(cookie=token, uid="", game_id=None)
            header.update(used_headers)
            header.update({"version": "2.25"})
            data = {
                "pageIndex": "1",
                "pageSize": "20",
                "timeType": "0",
                "searchType": "1",
                "forumId": "9",
                "gameId": "3",
            }
            return await self._waves_request(FORUM_LIST_URL, "POST", header, data=data)
        except Exception as e:
            logger.exception("get_form_list", e)

    async def do_like(self, roleId: str, token: str, postId, toUserId):
        """点赞"""
        try:
            header = await get_base_header()
            used_headers = await self.get_used_headers(
                cookie=token, uid=roleId, needToken=True, game_id=None
            )
            header.update(used_headers)
            data = {
                "gameId": "3",  # 鸣潮
                "likeType": "1",  # 1.点赞帖子 2.评论
                "operateType": "1",  # 1.点赞 2.取消
                "postId": postId,
                "toUserId": toUserId,
            }
            return await self._waves_request(LIKE_URL, "POST", header, data=data)
        except Exception as e:
            logger.exception("do_like", e)

    async def do_sign_in(self, roleId: str, token: str):
        """签到"""
        try:
            header = await get_base_header()
            used_headers = await self.get_used_headers(
                cookie=token, uid=roleId, needToken=True, game_id=None
            )
            header.update(used_headers)
            data = {"gameId": "2"}
            return await self._waves_request(SIGN_IN_URL, "POST", header, data=data)
        except Exception as e:
            logger.exception("do_sign_in", e)

    async def do_post_detail(self, roleId: str, token: str, postId: str):
        """浏览"""
        try:
            header = await get_base_header()
            used_headers = await self.get_used_headers(cookie=token, uid=roleId, game_id=None)
            header.update(
                {
                    "token": token,
                    "devCode": used_headers.get("did", ""),
                }
            )
            data = {
                "postId": postId,
                "showOrderType": "2",
                "isOnlyPublisher": "0",
            }
            return await self._waves_request(POST_DETAIL_URL, "POST", header, data=data)
        except Exception as e:
            logger.exception("do_post_detail", e)

    async def do_share(self, roleId: str, token: str):
        """分享"""
        try:
            header = await get_base_header()
            used_headers = await self.get_used_headers(
                cookie=token, uid=roleId, needToken=True, game_id=None
            )
            header.update(used_headers)
            data = {"gameId": "3"}
            return await self._waves_request(SHARE_URL, "POST", header, data=data)
        except Exception as e:
            logger.exception("do_share", e)
