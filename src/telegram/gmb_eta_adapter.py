#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GMB ETA 适配器 - 基于真实API结构
支持完整的路线查询、站点信息和ETA获取
"""

import requests
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import json

@dataclass
class GMBRoute:
    route_id: str
    route: str
    region: str
    orig_tc: str
    dest_tc: str
    company_code: str = "GMB"

@dataclass
class GMBStop:
    stop_id: str
    stop_seq: int
    name_tc: str
    name_sc: str
    name_en: str

@dataclass
class GMBETA:
    eta_seq: int
    diff: int
    timestamp: str
    remarks_tc: str
    remarks_sc: str
    remarks_en: str

class GMBETAAdapter:
    def __init__(self):
        self.base_url = "https://data.etagmb.gov.hk"
        self.session = requests.Session()

    async def _make_request(self, endpoint: str) -> Dict[str, Any]:
        """发送API请求"""
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"API请求失败: {e}")
            return {}

    async def find_route_details(self, region: str, route_code: str) -> Optional[GMBRoute]:
        """查找特定地区和路线的详细信息"""
        # 使用发现的详细端点格式
        data = await self._make_request(f"/route/{region}/{route_code}")

        if data.get("type") == "Route" and data.get("data"):
            route_data = data["data"][0]  # 取第一个方向的数据
            return GMBRoute(
                route_id=str(route_data["route_id"]),
                route=route_data["route"],
                region=region.lower(),
                orig_tc=route_data["orig_tc"],
                dest_tc=route_data["dest_tc"],
                company_code=route_data.get("company_code", "GMB")
            )

        return None

    async def get_route_stops(self, route_id: str, route_seq: int = 1) -> List[GMBStop]:
        """获取路线的站点信息"""
        data = await self._make_request(f"/route-stop/{route_id}/{route_seq}")

        if data.get("type") == "Route-Stop" and data.get("data", {}).get("route_stops"):
            stops = []
            for stop_data in data["data"]["route_stops"]:
                stop = GMBStop(
                    stop_id=str(stop_data["stop_id"]),
                    stop_seq=stop_data["stop_seq"],
                    name_tc=stop_data["name_tc"],
                    name_sc=stop_data["name_sc"],
                    name_en=stop_data["name_en"]
                )
                stops.append(stop)
            return stops

        return []

    async def get_stop_eta(self, route_id: str, route_seq: int, stop_seq: int) -> List[GMBETA]:
        """获取站点的ETA信息"""
        data = await self._make_request(f"/eta/route-stop/{route_id}/{route_seq}/{stop_seq}")

        if data.get("type") == "ETA-Route-Stop" and data.get("data", {}).get("eta"):
            etas = []
            for eta_data in data["data"]["eta"]:
                eta = GMBETA(
                    eta_seq=eta_data["eta_seq"],
                    diff=eta_data["diff"],
                    timestamp=eta_data["timestamp"],
                    remarks_tc=eta_data["remarks_tc"],
                    remarks_sc=eta_data["remarks_sc"],
                    remarks_en=eta_data["remarks_en"]
                )
                etas.append(eta)
            return etas

        return []

    async def find_ching_tsuen_wai_routes(self) -> List[GMBRoute]:
        """查找青磚圍相關路線"""
        # 先获取NT地区所有路线
        data = await self._make_request("/route/NT")

        if data.get("type") == "Routes-Regional" and data.get("data", {}).get("routes"):
            available_routes = data["data"]["routes"]

            # 已知青磚圍相關路線（基于之前分析）
            ching_patterns = ["81", "95", "95A", "95K", "95M"]
            matching_routes = []

            for route_num in available_routes:
                if route_num in ching_patterns:
                    # 获取详细路线信息
                    route_info = await self.find_route_details("NT", route_num)
                    if route_info:
                        matching_routes.append(route_info)

            return matching_routes

        return []

    async def get_route_42_eta(self, stop_seq: int = 1) -> Dict[str, Any]:
        """獲取42號小巴指定站序的ETA信息"""
        try:
            route_id = "2001012"  # 42號小巴的固定route_id
            route_seq = 1  # 使用方向1

            # 獲取指定站序的ETA
            eta_data = await self._make_request(f"/eta/route-stop/{route_id}/{route_seq}/{stop_seq}")

            if eta_data.get("type") == "ETA-Route-Stop" and eta_data.get("data", {}).get("eta"):
                etas = []
                for eta_data_item in eta_data["data"]["eta"]:
                    eta = GMBETA(
                        eta_seq=eta_data_item["eta_seq"],
                        diff=eta_data_item["diff"],
                        timestamp=eta_data_item["timestamp"],
                        remarks_tc=eta_data_item["remarks_tc"],
                        remarks_sc=eta_data_item["remarks_sc"],
                        remarks_en=eta_data_item["remarks_en"]
                    )
                    etas.append(eta)

                # 獲取站點信息
                stop_data = await self._make_request(f"/route-stop/{route_id}/{route_seq}")
                stop_name = "未知站點"

                if stop_data.get("type") == "Route-Stop" and stop_data.get("data", {}).get("route_stops"):
                    for stop in stop_data["data"]["route_stops"]:
                        if stop["stop_seq"] == stop_seq:
                            stop_name = stop["name_tc"]
                            break

                return {
                    "success": True,
                    "route_id": route_id,
                    "stop_seq": stop_seq,
                    "stop_name": stop_name,
                    "etas": etas,
                    "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            else:
                return {
                    "success": False,
                    "error": f"無法獲取第{stop_seq}站的ETA信息",
                    "stop_seq": stop_seq
                }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "stop_seq": stop_seq
            }

    def format_route_42_text(self, result: Dict[str, Any]) -> str:
        """格式化42號小巴ETA信息"""
        if not result.get("success"):
            return f"❌ 獲取42號小巴ETA失敗: {result.get('error', '未知錯誤')}"

        stop_seq = result["stop_seq"]
        stop_name = result["stop_name"]
        etas = result["etas"]
        update_time = result["update_time"]

        text = f"🚐 **42號專線小巴** 第{stop_seq}站\n\n"
        text += f"📍 **站點**: {stop_name}\n"
        text += f"⏰ **更新時間**: {update_time}\n\n"

        if etas:
            text += "🚌 **即將到達班次**:\n"
            for eta in etas:
                arrival_time = eta.timestamp.split("T")[1][:5] if "T" in eta.timestamp else eta.timestamp
                text += f"  • {arrival_time} 到達 (還有 {eta.diff} 分鐘)\n"
                if eta.remarks_en and eta.remarks_en != "Normal":
                    text += f"    備注: {eta.remarks_en}\n"
        else:
            text += "🚫 目前沒有即將到達的班次\n"

        text += f"\n📊 路線: 青磚圍 ↔ 屯門市中心"
        text += f"\n🌐 數據來源: 香港運輸署GMB實時到達系統"

        return text

def get_gmb_adapter() -> GMBETAAdapter:
    """獲取GMB ETA適配器實例"""
    return GMBETAAdapter()

def cleanup_gmb_adapter(adapter: GMBETAAdapter) -> None:
    """清理GMB ETA適配器資源"""
    if adapter and hasattr(adapter, 'session'):
        adapter.session.close()

if __name__ == "__main__":
    # 運行演示
    async def demo():
        adapter = get_gmb_adapter()
        try:
            # 測試42號小巴
            result = await adapter.get_route_42_eta(1)
            print("42號小巴第1站ETA:", result)

            # 測試格式化輸出
            formatted_text = adapter.format_route_42_text(result)
            print("格式化輸出:", formatted_text)
        finally:
            cleanup_gmb_adapter(adapter)

    asyncio.run(demo())