from gsuid_core.status.plugin_status import register_status

from ..utils.database.models import RoverSign
from ..utils.image import get_ICON
from ..utils.util import get_today_date, get_yesterday_date


async def get_sign_num():
    return await RoverSign.get_sign_on_count()


async def get_today_sign_num():
    return await RoverSign.get_sign_count_by_date(get_today_date())


async def get_yesterday_sign_num():
    return await RoverSign.get_sign_count_by_date(get_yesterday_date())


register_status(
    get_ICON(),
    "RoverSign",
    {
        "开启签到": get_sign_num,
        "今日签到": get_today_sign_num,
        "昨日签到": get_yesterday_sign_num,
    },
)
