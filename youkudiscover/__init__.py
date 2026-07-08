import json
import re
from typing import Any, Dict, List, Tuple

from app import schemas
from app.core.cache import cached
from app.core.config import settings
from app.core.event import Event, eventmanager
from app.log import logger
from app.plugins import _PluginBase
from app.schemas import DiscoverSourceEventData
from app.schemas.types import ChainEventType
from app.utils.http import RequestUtils


CHANNEL_PARAMS = {
    "tv": {"Name": "电视剧", "Url": "https://tv.youku.com", "Type": "电视剧"},
    "movie": {"Name": "电影", "Url": "https://movie.youku.com", "Type": "电影"},
    "variety": {"Name": "综艺", "Url": "https://zy.youku.com", "Type": "电视剧"},
    "anime": {"Name": "动漫", "Url": "https://comic.youku.com", "Type": "电视剧"},
    "children": {"Name": "少儿", "Url": "https://child.youku.com", "Type": "电视剧"},
    "documentary": {"Name": "纪录片", "Url": "https://jilupian.youku.com", "Type": "电视剧"},
}

FILTERS = {
    "tv": {
        "genre": ["古装", "都市", "悬疑", "爱情", "家庭", "喜剧", "剧情", "年代", "武侠", "科幻"],
        "area": ["内地", "香港", "台湾", "韩国", "日本", "美国", "英国"],
        "year": ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017"],
    },
    "movie": {
        "genre": ["动作", "喜剧", "爱情", "科幻", "悬疑", "犯罪", "战争", "剧情", "动画", "恐怖"],
        "area": ["内地", "香港", "台湾", "美国", "韩国", "日本", "英国", "法国", "印度"],
        "year": ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017"],
    },
    "variety": {
        "genre": ["真人秀", "脱口秀", "音乐", "旅行", "美食", "亲子", "竞技", "晚会", "生活"],
        "area": ["内地", "韩国", "日本", "美国"],
        "year": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    },
    "anime": {
        "genre": ["热血", "冒险", "搞笑", "恋爱", "科幻", "奇幻", "校园", "少儿"],
        "area": ["内地", "日本", "欧美"],
        "year": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    },
    "children": {
        "genre": ["动画", "儿歌", "故事", "益智", "早教", "亲子"],
        "area": ["内地", "欧美", "日本", "韩国"],
        "year": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    },
    "documentary": {
        "genre": ["自然", "历史", "人文", "社会", "科技", "美食", "旅行", "军事"],
        "area": ["内地", "美国", "英国", "日本", "韩国"],
        "year": ["2026", "2025", "2024", "2023", "2022", "2021", "2020"],
    },
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.youku.com/",
}


def _append_image_domain(domain: str):
    if domain not in settings.SECURITY_IMAGE_DOMAINS:
        settings.SECURITY_IMAGE_DOMAINS.append(domain)


def _chip_group(label: str, model: str, chips: List[dict], show: str = None) -> dict:
    props = {"class": "flex justify-start items-center"}
    if show:
        props["show"] = show
    return {
        "component": "div",
        "props": props,
        "content": [
            {
                "component": "div",
                "props": {"class": "mr-5"},
                "content": [{"component": "VLabel", "text": label}],
            },
            {
                "component": "VChipGroup",
                "props": {"model": model},
                "content": chips,
            },
        ],
    }


def _chips(values: List[str]) -> List[dict]:
    return [
        {
            "component": "VChip",
            "props": {"filter": True, "tile": True, "value": value},
            "text": value,
        }
        for value in values
    ]


class YouKuDiscover(_PluginBase):
    """
    优酷探索插件，让探索支持优酷的数据浏览
    """

    plugin_name = "优酷探索"
    plugin_desc = "让探索支持优酷的数据浏览。"
    plugin_icon = "https://img.alicdn.com/imgextra/i3/O1CN01ghpJt71zQnD4ayHfK_!!6000000006757-2-tps-242-96.png"
    plugin_version = "1.0.0"
    plugin_author = "DDSRem"
    author_url = "https://github.com/DDSRem"
    plugin_config_prefix = "youkudiscover_"
    plugin_order = 99
    auth_level = 1

    _enabled = False

    def init_plugin(self, config: dict = None):
        if config:
            self._enabled = config.get("enabled")
        _append_image_domain("ykimg.com")
        _append_image_domain("vthumb.ykimg.com")
        _append_image_domain("img.alicdn.com")

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        pass

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/youku_discover",
                "endpoint": self.youku_discover,
                "methods": ["GET"],
                "summary": "优酷探索数据源",
                "description": "获取优酷探索数据",
            }
        ]

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        return [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "enabled",
                                            "label": "启用插件",
                                        },
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ], {"enabled": False}

    def get_page(self) -> List[dict]:
        pass

    @cached(region="youku_discover", ttl=1800, skip_none=True)
    def __request(self, mtype: str) -> List[Dict]:
        channel = CHANNEL_PARAMS.get(mtype, CHANNEL_PARAMS["tv"])
        res = RequestUtils(headers=HEADERS).get_res(channel["Url"])
        if res is None:
            raise ConnectionError("无法连接优酷，请检查网络连接！")
        if not res.ok:
            raise ValueError(f"请求优酷频道页失败：{res.text}")
        matched = re.search(
            r"window\.__INITIAL_DATA__\s*=\s*(\{.*?});\s*</script>",
            res.text,
            re.S,
        )
        if not matched:
            return []
        data_text = matched.group(1)
        data_text = data_text.replace(":undefined", ":null")
        data_text = data_text.replace("[undefined", "[null")
        data_text = data_text.replace(",undefined", ",null")
        data = json.loads(data_text)
        return self.__find_show_items(data)

    @staticmethod
    def __find_show_items(data: Any) -> List[dict]:
        items = []

        def walk(value: Any):
            if isinstance(value, dict):
                if (
                    value.get("action_type") in {"JUMP_TO_SHOW", "JUMP_TO_VIDEO"}
                    and value.get("action_value")
                    and value.get("title")
                ):
                    items.append(value)
                for child in value.values():
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(data)
        return items

    @staticmethod
    def __image_url(item: dict) -> str:
        image_url = item.get("img") or item.get("picUrl") or item.get("cover") or ""
        if image_url.startswith("//"):
            image_url = f"https:{image_url}"
        if image_url.startswith("http://"):
            image_url = image_url.replace("http://", "https://", 1)
        return image_url

    def __to_media(self, item: dict, mtype: str) -> schemas.MediaInfo:
        media_type = CHANNEL_PARAMS.get(mtype, CHANNEL_PARAMS["tv"])["Type"]
        return schemas.MediaInfo(
            type=media_type,
            title=item.get("title"),
            title_year=item.get("title"),
            mediaid_prefix="youku",
            media_id=str(item.get("action_value") or item.get("id")),
            poster_path=self.__image_url(item),
        )

    @staticmethod
    def __match_filter(item: dict, *filters: str) -> bool:
        terms = [term for term in filters if term]
        if not terms:
            return True
        text = " ".join(
            str(item.get(key) or "")
            for key in ["title", "subtitle", "summary", "category", "action_value"]
        )
        return all(term in text for term in terms)

    def youku_discover(
        self,
        mtype: str = "tv",
        genre: str = None,
        area: str = None,
        year: str = None,
        page: int = 1,
        count: int = 20,
    ) -> List[schemas.MediaInfo]:
        try:
            result = self.__request(mtype)
        except Exception as err:
            logger.error(str(err))
            return []
        medias = []
        seen = set()
        for item in result:
            if not self.__match_filter(item, genre, area, year):
                continue
            media = self.__to_media(item, mtype)
            if not media.title or media.media_id in seen:
                continue
            seen.add(media.media_id)
            medias.append(media)
        start = max(int(page) - 1, 0) * int(count)
        end = start + int(count)
        return medias[start:end]

    @staticmethod
    def youku_filter_ui() -> List[dict]:
        mtype_ui = [
            {
                "component": "VChip",
                "props": {"filter": True, "tile": True, "value": key},
                "text": value["Name"],
            }
            for key, value in CHANNEL_PARAMS.items()
        ]
        ui = [_chip_group("种类", "mtype", mtype_ui)]
        for channel_key, filters in FILTERS.items():
            ui.append(
                _chip_group(
                    "类型",
                    "genre",
                    _chips(filters["genre"]),
                    show="{{mtype == '" + channel_key + "'}}",
                )
            )
            ui.append(
                _chip_group(
                    "地区",
                    "area",
                    _chips(filters["area"]),
                    show="{{mtype == '" + channel_key + "'}}",
                )
            )
            ui.append(
                _chip_group(
                    "年代",
                    "year",
                    _chips(filters["year"]),
                    show="{{mtype == '" + channel_key + "'}}",
                )
            )
        return ui

    @eventmanager.register(ChainEventType.DiscoverSource)
    def discover_source(self, event: Event):
        if not self._enabled:
            return
        event_data: DiscoverSourceEventData = event.event_data
        youku_source = schemas.DiscoverMediaSource(
            name="优酷",
            mediaid_prefix="youkudiscover",
            api_path=f"plugin/YouKuDiscover/youku_discover?apikey={settings.API_TOKEN}",
            filter_params={
                "mtype": "tv",
                "genre": None,
                "area": None,
                "year": None,
            },
            filter_ui=self.youku_filter_ui(),
            depends={
                "genre": ["mtype"],
                "area": ["mtype"],
                "year": ["mtype"],
            },
        )
        if not event_data.extra_sources:
            event_data.extra_sources = [youku_source]
        else:
            event_data.extra_sources.append(youku_source)

    def stop_service(self):
        pass
