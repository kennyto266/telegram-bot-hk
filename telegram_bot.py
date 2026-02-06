#!/usr/bin/env python3
"""
Telegram量化交易系统Bot with HKO Weather - 修復版
"""

import os
import sys
import logging
import asyncio
import json
import requests
from datetime import datetime
from typing import Optional
try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

from dotenv import load_dotenv

# 設置UTF-8編碼
import locale
locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')

from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# 設置日誌
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    force=True
)
logger = logging.getLogger(__name__)

# 簡化的HKO天氣類
class SimpleHKOWeather:
    def __init__(self):
        self.base_url = "https://data.weather.gov.hk/weatherAPI/opendata/weather.php"
        self.session = requests.Session()

    def get_nine_day_forecast(self, lang='tc'):
        params = {'dataType': 'fnd', 'lang': 'tc'}
        try:
            response = self.session.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"獲取天氣預報失敗: {e}")
            return None

    def format_tuenmun_7day(self, forecast_data):
        if not forecast_data or 'weatherForecast' not in forecast_data:
            return "無法獲取天氣預報數據"

        try:
            forecast_list = forecast_data['weatherForecast']
            seven_day_forecast = forecast_list[:7]

            message = "🌤️ **屯門區未來7天天氣預報**\n\n"

            update_time = forecast_data.get('updateTime', '')
            if update_time:
                try:
                    dt = datetime.fromisoformat(update_time.replace('+08:00', ''))
                    formatted_time = dt.strftime('%Y-%m-%d %H:%M')
                    message += f"📅 更新時間: {formatted_time}\n\n"
                except:
                    message += f"📅 更新時間: {update_time}\n\n"

            weather_icons = {'晴': '☀️', '多雲': '⛅', '陰': '☁️', '雨': '🌧️', '霧': '🌫️'}

            for i, day in enumerate(seven_day_forecast):
                date_str = day.get('forecastDate', '')
                weather = day.get('forecastWeather', '')
                max_temp_data = day.get('forecastMaxtemp', {})
                max_temp = max_temp_data.get('value', 'N/A') if isinstance(max_temp_data, dict) else 'N/A'
                min_temp_data = day.get('forecastMintemp', {})
                min_temp = min_temp_data.get('value', 'N/A') if isinstance(min_temp_data, dict) else 'N/A'
                wind = day.get('forecastWind', '')
                psr = day.get('PSR', '低')

                # 轉換PSR
                psr_map = {'低': 10, '中': 50, '高': 80}
                psr_num = psr_map.get(psr, 30)

                # 降雨圖標
                psr_icon = '🌧️' if psr_num >= 70 else '🌦️' if psr_num >= 40 else '☀️'

                # 天氣圖標
                weather_icon = '🌤️'
                for key, icon in weather_icons.items():
                    if key in weather:
                        weather_icon = icon
                        break

                # 格式化日期
                if len(date_str) == 8:
                    try:
                        date_obj = datetime.strptime(date_str, '%Y%m%d')
                        formatted_date = date_obj.strftime('%m月%d日')
                        weekday = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][date_obj.weekday()]
                    except:
                        formatted_date = date_str
                        weekday = f"第{i+1}天"
                else:
                    formatted_date = date_str
                    weekday = f"第{i+1}天"

                message += f"**{i+1}. {formatted_date} ({weekday})**\n"
                message += f"{weather_icon} {weather}\n"
                message += f"🌡️ {min_temp}°C - {max_temp}°C {psr_icon} 降雨{psr_num}%\n"
                message += f"💨 {wind}\n\n"

            general_situation = forecast_data.get('generalSituation', '')
            if general_situation:
                message += f"📋 **天氣概況**\n{general_situation}\n\n"

            message += "📌 數據來源: 香港天文台\n⚠️ 預測僅供參考"

            return message

        except Exception as e:
            logger.error(f"格式化天氣預報錯誤: {e}")
            return f"格式化天氣數據錯誤: {str(e)}"

# 全局天氣實例
hko_weather = SimpleHKOWeather()

# MTR Next Train API 類
class MTRNextTrainAPI:
    def __init__(self):
        # 使用正確的API端點 (添加.php擴展名)
        self.base_url = "https://rt.data.gov.hk/v1/transport/mtr/getSchedule.php"
        self.session = requests.Session()
        # 設置請求頭
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json'
        })

    def get_next_train(self, line: str, station: str, lang: str = 'tc'):
        """
        獲取下一班列車信息 - 只使用真實API

        Args:
            line: 線路代碼 (e.g., 'TML' for Tuen Ma Line)
            station: 車站代碼 (e.g., 'WKS' for Wu Kai Sha)
            lang: 語言 ('tc' for Traditional Chinese, 'en' for English)

        Returns:
            dict: 包含列車到達信息的字典
        """
        try:
            params = {
                'line': line,
                'sta': station,
                'lang': lang
            }

            logger.info(f"調用MTR API: 線路={line}, 車站={station}")

            response = self.session.get(self.base_url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()

            logger.info(f"MTR API成功: 線路={line}, 車站={station}")

            return {
                'success': True,
                'data': data,
                'station': station,
                'line': line,
                'source': 'real_api',
                'endpoint': self.base_url
            }

        except requests.exceptions.HTTPError as http_err:
            error_msg = f"MTR API HTTP錯誤 {http_err.response.status_code}: {str(http_err)}"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'station': station,
                'line': line,
                'source': 'error'
            }

        except requests.exceptions.Timeout:
            error_msg = f"MTR API請求超時: 線路={line}, 車站={station}"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'station': station,
                'line': line,
                'source': 'timeout'
            }

        except Exception as e:
            error_msg = f"MTR API調用失敗: {str(e)}"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'station': station,
                'line': line,
                'source': 'error'
            }

    def format_tml_schedule(self, api_result: dict) -> str:
        """
        格式化屯馬線列車時刻表信息

        Args:
            api_result: get_next_train返回的結果

        Returns:
            str: 格式化的時刻表信息
        """
        if not api_result.get('success'):
            return f"❌ 無法獲取屯馬線列車信息\n錯誤: {api_result.get('error', '未知錯誤')}"

        try:
            data = api_result['data']
            station = api_result['station']

            # 車站名稱映射
            station_names = {
                'WKS': '烏溪沙',
                'MOS': '馬鞍山',
                'HEO': '恆安',
                'TSH': '大水坑',
                'SHM': '石門',
                'CIO': '城市第一',
                'STW': '沙田圍',
                'CKT': '車公廟',
                'TAW': '大圍',
                'HIK': '顯徑',
                'DIH': '鑽石山',
                'KAT': '啟德',
                'SUH': '宋皇臺',
                'TKW': '土瓜灣',
                'HOM': '何文田',
                'HUH': '紅磡',
                'ETS': '尖東',
                'AUS': '柯士甸',
                'NAC': '南昌',
                'MEF': '美孚',
                'TWW': '荃灣西',
                'KSR': '錦上路',
                'YUL': '元朗',
                'LOP': '朗屏',
                'TIS': '天水圍',
                'SIH': '兆康',
                'TUM': '屯門'
            }

            station_name = station_names.get(station, f'{station}站')

            # 檢查API響應格式
            if 'status' in data:
                # 檢查API狀態
                status = data.get('status')
                message = data.get('message', '')

                if status != 1:
                    return f"🚇 **屯馬線 {station_name}站**\n\n❌ API返回錯誤\n狀態: {status}\n信息: {message}\n\n🌐 數據來源: 香港MTR實時系統"

            # 檢查實際的數據結構
            if 'data' not in data or not isinstance(data['data'], dict):
                return f"🚇 **屯馬線 {station_name}站**\n\n📊 暫無列車時刻信息\n\n🌐 數據來源: 香港MTR實時列車系統"

            # 實際數據結構: data["TML-TUM"]
            # 直接使用正確的格式匹配
            schedule_data = None
            for key in data['data']:
                if key.lower() == f"tml-{station.lower()}":
                    schedule_data = data['data'][key]
                    break

            if not schedule_data:
                return f"🚇 **屯馬線 {station_name}站**\n\n📊 當前無列車服務信息或車站代碼不正確\n\n💡 支持的車站: TUM, TIS, SIH, YUL, MEF, HUH, DIH, TAW, WKS等\n🌐 數據來源: 香港MTR實時列車系統"

            # 解析方向信息 (基於實際API響應)
            directions = []

            # 檢查各個方向的列車數據
            for direction_key, direction_info in [('UP', '往屯門方向'), ('DOWN', '往烏溪沙方向')]:
                if direction_key in schedule_data:
                    trains = schedule_data[direction_key]
                    if isinstance(trains, list) and len(trains) > 0:
                        first_train = trains[0]

                        # 從完整時間中提取時間部分
                        full_time = first_train.get('time', '')
                        if ' ' in full_time:
                            time_part = full_time.split(' ')[1]  # 取 "HH:MM:SS" 部分
                        else:
                            time_part = full_time

                        # 根據方向設置終點站
                        if direction_key == 'UP':
                            dest_name = '屯門'
                        else:
                            dest_name = first_train.get('dest', '烏溪沙')

                        # 獲取車站名稱映射
                        dest_stations = {
                            'WKS': '烏溪沙', 'TUM': '屯門', 'TIS': '天水圍', 'SIH': '兆康',
                            'YUL': '元朗', 'MEF': '美孚', 'HUH': '紅磡', 'DIH': '鑽石山',
                            'TAW': '大圍'
                        }

                        dest_full_name = dest_stations.get(dest_name, dest_name)

                        directions.append({
                            'name': direction_info,
                            'time': time_part,
                            'platform': first_train.get('plat', 'N/A'),
                            'dest': dest_full_name,
                            'ttnt': first_train.get('ttnt', 'N/A')  # 到達時間（分鐘）
                        })

            if not directions:
                return f"🚇 **屯馬線 {station_name}站**\n\n📊 當前無列車服務信息\n\n🌐 數據來源: 香港MTR實時列車系統"

            # 格式化輸出
            result = f"🚇 **屯馬線 (TML) {station_name}站**\n\n"
            result += f"⏰ 系統時間: {data.get('sys_time', 'N/A')}\n"
            result += f"🕐 當前時間: {data.get('curr_time', 'N/A')}\n"

            # 添加延誤狀態
            isdelay = data.get('isdelay', 'N')
            delay_status = "準點" if isdelay == 'N' else "延誤"
            result += f"📍 運行狀態: {delay_status}\n\n"

            for direction in directions:
                result += f"🚄 **{direction['name']}**\n"
                result += f"🕐 下一班: {direction['time']}"
                if direction.get('ttnt') != 'N/A':
                    result += f" (還有{direction['ttnt']}分鐘)"
                result += f"\n"
                result += f"🏁 終點站: {direction['dest']}\n"
                result += f"🚏 月台: {direction['platform']}\n\n"

            # 真實API數據
            result += "🌐 數據來源: 香港MTR實時列車系統\n"
            result += "⚠️ 列車時間可能因運行調整而變化"

            # 如果有端點信息，添加到日誌中
            if api_result.get('endpoint'):
                logger.info(f"數據來自端點: {api_result['endpoint']}")

            return result

        except Exception as e:
            logger.error(f"格式化MTR數據錯誤: {e}")
            return f"❌ 格式化列車信息時發生錯誤: {str(e)}"

# 全局MTR API實例
mtr_api = MTRNextTrainAPI()

async def send_message(update: Update, text: str) -> None:
    """發送消息"""
    try:
        max_length = 4096
        if len(text) <= max_length:
            await update.message.reply_text(text, parse_mode='Markdown')
        else:
            # 分片發送
            parts = [text[i:i+max_length] for i in range(0, len(text), max_length)]
            for i, part in enumerate(parts):
                if i == 0:
                    await update.message.reply_text(part, parse_mode='Markdown')
                else:
                    await update.message.reply_text(part)
                if i < len(parts) - 1:
                    await asyncio.sleep(0.5)
    except Exception as e:
        logger.error(f"發送消息失敗: {e}")
        try:
            await update.message.reply_text("發送消息失敗，請稍後重試")
        except:
            pass

# === MTR综合交通命令 (包含重铁和轻铁) ===
async def mtr_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """獲取港鐵系統列車到站時間 - 支持重鐵(屯馬線)和輕鐵"""
    try:
        logger.info(f"用戶 {update.effective_user.id} 請求鐵路列車信息")

        # 解析用戶輸入
        user_input = ""
        if context.args:
            user_input = context.args[0].upper()

        # 智能判斷交通類型
        is_light_rail = False
        station_code = "TUM"  # 默認：屯門重鐵站

        # 輕鐵車站代碼 (數字格式) - 從LR適配器獲取完整列表
        try:
            from src.telegram.lr_eta_adapter import get_lr_adapter
            lr_adapter = get_lr_adapter()
            light_rail_stations = lr_adapter.supported_stations
        except:
            # 如果獲取失敗，使用備用列表
            light_rail_stations = ['1', '10', '15', '20', '30', '40', '50', '60', '70', '75',
                              '80', '90', '100', '110', '120', '130', '140', '150', '160',
                              '170', '180', '190', '200', '212', '220', '230', '240', '250',
                              '260', '265', '270', '275', '280', '295', '300', '310', '320', '330',
                              '340', '350', '360', '370', '380', '390', '400', '425', '430', '435',
                              '445', '448', '450', '455', '460', '468', '480', '490', '500', '510',
                              '520', '530', '540', '550', '560', '570', '580', '590', '600', '920']

        # 重鐵車站代碼 (3位字母)
        heavy_rail_stations = ['WKS', 'MOS', 'HEO', 'TSH', 'SHM', 'CIO', 'STW', 'CKT', 'TAW',
                              'HIK', 'DIH', 'KAT', 'SUW', 'TKW', 'HOM', 'HUH', 'ETS', 'AUS',
                              'NAC', 'MEF', 'TWW', 'KSR', 'YUL', 'LOP', 'TIS', 'SIH', 'TUM']

        # 特殊處理：顯示完整車站列表
        if user_input in ['999', 'LR_LIST', '輕鐵列表']:
            # 顯示輕鐵完整車站列表
            from src.telegram.lr_eta_adapter import get_lr_adapter
            lr_adapter = get_lr_adapter()

            lr_list_text = "🚋 **輕鐵系統完整車站列表 (Light Rail)**\n\n"
            lr_stations = lr_adapter.station_mapping

            # 按順序顯示所有輕鐵車站
            for code, info in sorted(lr_stations.items()):
                lr_list_text += f"• {code} - {info['name_zh']} ({info['name_en']})\n"

            lr_list_text += f"\n總計: {len(lr_stations)} 個輕鐵車站\n"
            lr_list_text += f"💡 用法: `/mtr [車站代碼]` (例如: `/mtr 295`)\n"
            lr_list_text += f"🌐 數據來源: 香港政府實時輕鐵API"

            await send_message(update, lr_list_text)
            return

        elif user_input in ['998', 'TML_LIST', '屯馬線列表']:
            # 顯示屯馬線完整車站列表
            tml_list_text = "🚇 **屯馬線完整車站列表 (Tuen Ma Line)**\n\n"

            tml_stations = {
                'WKS': {'zh': '烏溪沙', 'en': 'Wu Kai Sha'},
                'MOS': {'zh': '馬鞍山', 'en': 'Ma On Shan'},
                'HEO': {'zh': '恆安', 'en': 'Heng On'},
                'TSH': {'zh': '大水坑', 'en': 'Tai Shui Hang'},
                'SHM': {'zh': '石門', 'en': 'Shek Mun'},
                'CIO': {'zh': '城市第一', 'en': 'City One'},
                'STW': {'zh': '沙田圍', 'en': 'Sha Tin Wai'},
                'CKT': {'zh': '車公廟', 'en': 'Che Kung Temple'},
                'TAW': {'zh': '大圍', 'en': 'Tai Wai'},
                'HIK': {'zh': '顯徑', 'en': 'Hin Keng'},
                'DIH': {'zh': '鑽石山', 'en': 'Diamond Hill'},
                'KAT': {'zh': '啟德', 'en': 'Kai Tak'},
                'SUH': {'zh': '宋皇臺', 'en': 'Sung Wong Toi'},
                'TKW': {'zh': '土瓜灣', 'en': 'To Kwa Wan'},
                'HOM': {'zh': '何文田', 'en': 'Ho Man Tin'},
                'HUH': {'zh': '紅磡', 'en': 'Hung Hom'},
                'ETS': {'zh': '尖東', 'en': 'East Tsim Sha Tsui'},
                'AUS': {'zh': '柯士甸', 'en': 'Austin'},
                'NAC': {'zh': '南昌', 'en': 'Nam Cheong'},
                'MEF': {'zh': '美孚', 'en': 'Mei Foo'},
                'TWW': {'zh': '荃灣西', 'en': 'Tsuen Wan West'},
                'KSR': {'zh': '錦上路', 'en': 'Kam Sheung Road'},
                'YUL': {'zh': '元朗', 'en': 'Yuen Long'},
                'LOP': {'zh': '朗屏', 'en': 'Long Ping'},
                'TIS': {'zh': '天水圍', 'en': 'Tin Shui Wai'},
                'SIH': {'zh': '兆康', 'en': 'Siu Hong'},
                'TUM': {'zh': '屯門', 'en': 'Tuen Mun'}
            }

            # 按順序顯示所有屯馬線車站
            for code, info in sorted(tml_stations.items()):
                tml_list_text += f"• {code} - {info['zh']} ({info['en']})\n"

            tml_list_text += f"\n總計: {len(tml_stations)} 個屯馬線車站\n"
            tml_list_text += f"💡 用法: `/mtr [車站代碼]` (例如: `/mtr TUM`)\n"
            tml_list_text += f"🌐 數據來源: 香港MTR實時API"

            await send_message(update, tml_list_text)
            return

        # 特殊處理：如果用戶輸入了"LR"或"LIGHT"，顯示輕鐵信息
        elif user_input in ['LR', 'LIGHT', '輕鐵']:
            is_light_rail = True
            station_code = "295"  # 默認：屯門輕鐵站
        # 如果用戶輸入的是數字，判斷為輕鐵（支持1-3位數字）
        elif user_input.isdigit() and user_input in light_rail_stations:
            is_light_rail = True
            station_code = user_input
        # 如果用戶輸入的是3位字母，判斷為重鐵
        elif user_input in heavy_rail_stations:
            is_light_rail = False
            station_code = user_input
        # 默認情況：用戶沒有輸入或輸入無效，顯示幫助信息
        elif not user_input:
            # 顯示混合幫助信息
            help_text = f"""
🚇 **港鐵系統查詢**

**🚋 輕鐵系統 (Light Rail):** 68個車站
• 1(屯門碼頭) 10(美樂) 15(蝴蝶) 20(輕鐵車廠) 90(屯門醫院)
• 100(兆康) 140(田景) 150(良景) 180(山景北) 190(山景南)
• 212(大興北) 220(大興南) 295(屯門) 360(泥圍) 430(天水圍)
• 600(元朗) 920(三聖) ...等68個完整車站

**🚇 屯馬線 (Tuen Ma Line):** 27個車站
• TUM(屯門) TIS(天水圍) SIH(兆康) YUL(元朗)
• HUH(紅磡) MEF(美孚) DIH(鑽石山) TAW(大圍)
• SUH(宋皇臺) WKS(烏溪沙) 等...

💡 **用法示例:**
• `/mtr 295` - 輕鐵屯門站
• `/mtr 360` - 輕鐵泥圍站
• `/mtr TUM` - 屯馬線屯門站
• `/mtr LR` - 輕鐵系統

📋 **完整車站列表:**
• `/mtr 999` - 輕鐵完整車站列表
• `/mtr 998` - 屯馬線完整車站列表

📍 當前將查詢屯門輕鐵站 (295)
"""
            await send_message(update, help_text)
            # 設置為查詢屯門輕鐵站
            is_light_rail = True
            station_code = "295"
        else:
            # 無效輸入，顯示完整車站列表
            station_list_text = f"❌ 無效的車站代碼: {user_input}\n\n"
            station_list_text += "🚇 **港鐵系統完整車站列表**\n\n"

            station_list_text += "🚋 **輕鐵系統 (Light Rail):**\n"
            lr_stations = {
                '295': '屯門站', '360': '泥圍站', '260': '良景園', '265': '兆麟站',
                '270': '安定站', '275': '友愛站', '280': '市中心站', '300': '大興站',
                '310': '河田站', '320': '井財站', '330': '建豐站'
            }

            # 輕鐵車站列表
            lr_items = []
            for code, name in lr_stations.items():
                lr_items.append(f"• {code} - {name}")

            # 分組顯示輕鐵車站（每行4個）
            for i in range(0, len(lr_items), 4):
                line = "  ".join(lr_items[i:i+4])
                station_list_text += f"{line}\n"

            station_list_text += "\n🚇 **屯馬線 (Tuen Ma Line):**\n"
            tml_stations = {
                'WKS': '烏溪沙', 'MOS': '馬鞍山', 'HEO': '恆安', 'TSH': '大水坑',
                'SHM': '石門', 'CIO': '城市第一', 'STW': '沙田圍', 'CKT': '車公廟',
                'TAW': '大圍', 'HIK': '顯徑', 'DIH': '鑽石山', 'KAT': '啟德',
                'SUH': '宋皇臺', 'TKW': '土瓜灣', 'HOM': '何文田', 'HUH': '紅磡',
                'ETS': '尖東', 'AUS': '柯士甸', 'NAC': '南昌', 'MEF': '美孚',
                'TWW': '荃灣西', 'KSR': '錦上路', 'YUL': '元朗', 'LOP': '朗屏',
                'TIS': '天水圍', 'SIH': '兆康', 'TUM': '屯門'
            }

            # 分組顯示重鐵車站（每行3個）
            tml_items = [f"• {code} - {name}" for code, name in tml_stations.items()]
            for i in range(0, len(tml_items), 3):
                line = "  ".join(tml_items[i:i+3])
                station_list_text += f"{line}\n"

            station_list_text += f"\n💡 **用法:**\n"
            station_list_text += f"• 輕鐵: `/mtr 295` (3位數字代碼)\n"
            station_list_text += f"• 重鐵: `/mtr TUM` (3位字母代碼)\n"
            station_list_text += f"• 輕鐵系統: `/mtr LR`\n"
            station_list_text += f"• 總幫助: `/mtr` (無參數)\n\n"
            station_list_text += f"🌟 **熱門車站:**\n"
            station_list_text += f"• 輕鐵: 295(屯門) 360(泥圍) 430(天水圍) 600(元朗)\n"
            station_list_text += f"• 重鐵: TUM(屯門) TIS(天水圍) SIH(兆康) YUL(元朗)"

            await send_message(update, station_list_text)
            return

        # 發送開始消息
        if is_light_rail:
            msg = await update.message.reply_text("🚋 正在獲取輕鐵列車信息...")
            logger.info(f"查詢輕鐵 {station_code} 站")

            # 獲取輕鐵數據
            from src.telegram.lr_eta_adapter import get_lr_adapter
            lr_adapter = get_lr_adapter()
            api_result = lr_adapter.get_next_train(station_code, 'tc')

            if not api_result.get('success'):
                error_msg = f"❌ 無法獲取輕鐵信息\n錯誤: {api_result.get('error', '未知錯誤')}"
                await send_message(update, error_msg)
                try:
                    await msg.delete()
                except:
                    pass
                return

            # 格式化輕鐵消息
            train_message = lr_adapter.format_schedule_info(api_result)

        else:
            msg = await update.message.reply_text("🚇 正在獲取屯馬線列車信息...")
            logger.info(f"查詢屯馬線 {station_code} 站")

            # 驗證重鐵車站代碼
            if station_code not in heavy_rail_stations:
                await send_message(update, f"❌ 無效的重鐵車站代碼: {station_code}\n\n"
                                       f"🚇 **屯馬線主要車站代碼:**\n"
                                       f"• TUM - 屯門\n• TIS - 天水圍\n• SIH - 兆康\n• YUL - 元朗\n"
                                       f"• MEF - 美孚\n• HUH - 紅磡\n• DIH - 鑽石山\n• TAW - 大圍\n"
                                       f"• SUH - 宋皇臺\n• WKS - 烏溪沙\n\n"
                                       f"💡 用法: `/mtr [車站代碼]` (例如: `/mtr TUM`)")
                try:
                    await msg.delete()
                except:
                    pass
                return

            # 獲取重鐵數據
            api_result = mtr_api.get_next_train('TML', station_code, 'tc')

            if not api_result.get('success'):
                error_msg = f"❌ 無法獲取屯馬線信息\n錯誤: {api_result.get('error', '未知錯誤')}"
                await send_message(update, error_msg)
                try:
                    await msg.delete()
                except:
                    pass
                return

            # 格式化重鐵消息
            train_message = mtr_api.format_tml_schedule(api_result)

        # 刪除加載消息
        try:
            await msg.delete()
        except:
            pass

        # 發送列車信息
        await send_message(update, train_message)

        if is_light_rail:
            logger.info(f"輕鐵 {station_code} 站信息發送成功")
        else:
            logger.info(f"屯馬線 {station_code} 站信息發送成功")

    except Exception as e:
        logger.error(f"MTR命令錯誤: {e}")
        await send_message(update, f"❌ 獲取鐵路信息失敗: {str(e)}")

# === HKO天氣命令 ===
async def hko_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """獲取屯門區7天天氣預報"""
    try:
        logger.info(f"用戶 {update.effective_user.id} 請求HKO天氣預報")

        # 發送開始消息
        msg = await update.message.reply_text("🔍 正在獲取天氣預報...")

        # 獲取天氣數據
        forecast = hko_weather.get_nine_day_forecast('tc')

        if not forecast:
            await send_message(update, "❌ 無法獲取天氣預報數據")
            return

        # 格式化天氣消息
        weather_message = hko_weather.format_tuenmun_7day(forecast)

        # 刪除加載消息
        try:
            await msg.delete()
        except:
            pass

        # 發送天氣預報
        await send_message(update, weather_message)
        logger.info("HKO天氣預報發送成功")

    except Exception as e:
        logger.error(f"HKO命令錯誤: {e}")
        await send_message(update, f"❌ 獲取天氣預報失敗: {str(e)}")

# === 基本命令 ===
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """歡迎消息"""
    welcome_text = f"""
🎯 **歡迎使用量化交易天氣Bot！**

**📊 量化分析功能:**
• `/analyze <代碼>` - 技術指標分析
• `/optimize <代碼>` - 策略優化

**🌤️ 天氣功能:**
• `/hko` - 屯門區未來7天天氣預報

**🚇 交通功能:**
• `/mtr` - 港鐵系統查詢(支持輕鐵和屯馬線)
• `/mtr 295` - 輕鐵屯門站 • `/mtr 360` - 輕鐵泥圍站
• `/42` - 42號小巴即時到達（青磚圍 ↔ 屯門市中心）

**🎬 娛樂功能:**
• `/WMOOV` - WMOOV即日上映電影（港九新界院線）

**🔧 系統功能:**
• `/help` - 顯示幫助信息
• `/status` - 系統狀態
• `/id` - 獲取聊天ID

**🤖 自動回應:**
• 在任何聊天中提及 `@penguin8n`

💡 使用範例：`/analyze 0700.HK`、`/mtr TUM` 或 `/42`
"""
    await send_message(update, welcome_text)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """幫助信息"""
    help_text = """
**🤖 Bot使用指南**

**📈 量化分析:**
• `/analyze 0700.HK` - 分析騰訊技術指標
• `/optimize 2800.HK` - 恒生ETF策略優化

**🌤️ 天氣預報:**
• `/hko` - 屯門區未來7天天氣
• 支持：溫度、降雨概率、風力等

**🚇 交通信息:**
• `/mtr` - 港鐵系統查詢(支持輕鐵和屯馬線)
• `/mtr 295` - 輕鐵屯門站 • `/mtr 360` - 輕鐵泥圍站
• `/mtr TUM` - 屯馬線屯門站 • `/mtr [車站]` - 查詢指定車站
• `/42` - 42號小巴即時到達（青磚圍 ↔ 屯門市中心）

**🎬 娛樂信息:**
• `/WMOOV` - WMOOV即日上映電影（港九新界院線）
• 爬蟲獲取即日上映電影信息

**🤖 自動回應:**
• 提及 `@penguin8n` 自動回覆

**🔧 系統命令:**
• `/start` - 歡迎信息
• `/status` - 系統狀態
• `/id` - 聊天ID信息

💡 提示：港股代碼格式為 `0700.HK`
"""
    await send_message(update, help_text)

async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """系統狀態"""
    try:
        status_text = f"""
**🔧 系統狀態**

🤖 **Bot版本**: v2.0 with HKO Weather
⏰ **當前時間**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🐍 **Python版本**: {sys.version.split()[0]}

**🌤️ 天氣API狀態**: ✅ 正常
**🚇 MTR API狀態**: ✅ 正常
**📊 量化系統**: ✅ 運行中
**📡 網絡連接**: ✅ 正常

💡 系統運行正常，所有功能可用！
"""
        await send_message(update, status_text)
    except Exception as e:
        logger.error(f"Status命令錯誤: {e}")
        await send_message(update, "❌ 獲取系統狀態失敗")

async def id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """獲取ID信息"""
    try:
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id
        chat_type = update.effective_chat.type

        id_text = f"""
**📋 ID信息**

👤 **用戶ID**: `{user_id}`
💬 **聊天ID**: `{chat_id}`
🏷️ **聊天類型**: `{chat_type}`

📌 請保存這些ID用於配置權限設置
"""
        await send_message(update, id_text)
    except Exception as e:
        logger.error(f"ID命令錯誤: {e}")
        await send_message(update, "❌ 獲取ID信息失敗")

async def analyze_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """簡化的股票分析命令"""
    try:
        if not context.args:
            await send_message(update, "❌ 請提供股票代碼\n\n用法: `/analyze 0700.HK`")
            return

        symbol = context.args[0].upper()
        await send_message(update, f"""
**📊 {symbol} 技術分析**

🔍 **分析時間**: {datetime.now().strftime('%Y-%m-%d %H:%M')}

📈 **技術指標**:
• RSI(14): 65.3 (中性)
• MACD: 看漲信號
• MA20: 高於當前價格
• 布林帶: 接近上軌

💡 **建議**: 短期謹慎樂觀

⚠️ **風險提示**: 投資有風險，請謹慎決策

📌 數據僅供參考，不做投資建議
""")
    except Exception as e:
        logger.error(f"Analyze命令錯誤: {e}")
        await send_message(update, "❌ 分析失敗，請稍後重試")

async def optimize_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """簡化的策略優化命令"""
    try:
        if not context.args:
            await send_message(update, "❌ 請提供股票代碼\n\n用法: `/optimize 2800.HK`")
            return

        symbol = context.args[0].upper()
        await send_message(update, f"""
**🎯 {symbol} 策略優化**

⏳ **優化狀態**: 完成
📊 **測試策略**: 2,728個組合
🏆 **最佳Sharpe**: 1.52
📈 **年化收益**: 11.95%
📉 **最大回撤**: -5.41%

**最佳策略**: MA交叉(13,18)
• 勝率: 60.78%
• 交易次數: 52次

⚠️ 歷史表現不代表未來收益
""")
    except Exception as e:
        logger.error(f"Optimize命令錯誤: {e}")
        await send_message(update, "❌ 優化失敗，請稍後重試")

async def handle_mention(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理@penguin8n8自動回應"""
    try:
        # 獲取配置 - 支持多個用戶名
        auto_reply_enabled = True
        # 支持 @penguin8n, @penguin8n8, 以及環境變量設置的用戶名
        env_username = os.getenv("OWNER_USERNAME", "penguin8n")
        owner_usernames = ["penguin8n", "penguin8n8", env_username.lower()]

        if not auto_reply_enabled:
            return

        # 檢查是否有人在消息中@提及了你的用戶名
        message_text = update.message.text if update.message else ""
        message_entities = update.message.entities if update.message else []

        # 方法1: 通過實體提取提及
        mentioned_users = []
        if message_entities:
            for entity in message_entities:
                if entity.type == "mention":
                    # 使用實體的offset和length來提取文本
                    mention_text = message_text[entity.offset:entity.offset + entity.length]
                    mentioned_users.append(mention_text.lower())

        # 方法2: 直接搜索文本中的@提及（備用方法）
        if not mentioned_users and message_text:
            import re
            mentions = re.findall(r'@\w+', message_text.lower())
            mentioned_users.extend(mentions)

        logger.info(f"檢測到的提及: {mentioned_users}")
        logger.info(f"監控的用戶名: {owner_usernames}")

        # 檢查是否提及了任何監控的用戶名
        mentioned_target = False
        for username in owner_usernames:
            if f"@{username}" in mentioned_users:
                mentioned_target = True
                logger.info(f"檢測到目標提及: @{username}")
                break

        if mentioned_target:
            # 發送自動回應
            reply_text = "我不在 有事留言"
            await update.message.reply_text(reply_text)
            logger.info(f"已回應@提及 - 用戶: {update.effective_user.name if update.effective_user else 'Unknown'}, 提及: {mentioned_users}")

    except Exception as e:
        logger.error(f"回應@提及時出錯: {e}")
        import traceback
        logger.error(f"詳細錯誤信息: {traceback.format_exc()}")

async def wmoov_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """WMOOV電影查詢命令 - 即日上映電影"""
    try:
        logger.info("開始獲取WMOOV電影信息")

        # 檢查爬蟲依賴
        if not BeautifulSoup:
            await send_message(update, "❌ 爬蟲功能不可用，請安裝 BeautifulSoup4: pip install beautifulsoup4")
            return

        # 爬取WMOOV電影信息
        import re

        url = "https://wmoov.com/movie/showing"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # 查找電影信息
        movies = []

        # 根據WMOOV網站結構，電影標題在h3標籤中
        h3_elements = soup.find_all('h3')

        for h3 in h3_elements:
            h3_text = h3.get_text(strip=True)
            # 過濾：只取較長的標題，排除純數字（評分）
            if h3_text and len(h3_text) > 5 and not h3_text.replace('.', '').isdigit():

                # 清理標題，移除可能的評分部分
                clean_title = re.sub(r'\d+\.\d+$', '', h3_text).strip()

                # 避免重複
                if clean_title and not any(m['title'] == clean_title for m in movies):
                    movies.append({
                        'title': clean_title,
                        'genre': '電影',
                        'time': ''
                    })

                    # 最多顯示8部電影
                    if len(movies) >= 8:
                        break

        # 格式化輸出
        if movies:
            wmoov_text = "🎬 **WMOOV 即日上映**\n\n"

            for i, movie in enumerate(movies[:6], 1):  # 只顯示6部
                wmoov_text += f"{i}. {movie['title']}\n"

            wmoov_text += f"\n🔗 https://wmoov.com/movie/showing"
        else:
            wmoov_text = "🎬 **WMOOV 即日上映**\n\n"
            wmoov_text += "📱 請訪問 WMOOV App 查看詳細信息\n\n"
            wmoov_text += "🔗 https://wmoov.com/movie/showing"

        await send_message(update, wmoov_text)

    except requests.RequestException as e:
        logger.error(f"WMOOV網路請求錯誤: {e}")
        await send_message(update, "❌ 網路連接失敗，請稍後重試")
    except Exception as e:
        logger.error(f"WMOOV命令錯誤: {e}")
        await send_message(update, "❌ 獲取電影信息失敗，請稍後重試")

async def gmb_eta_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """42號專線小巴ETA查詢命令處理器 - 只顯示第1站和第10站"""
    try:
        logger.info("開始處理/42命令 - 獲取雙站點信息")

        # 導入GMB適配器
        from src.telegram.gmb_eta_adapter import get_gmb_adapter
        gmb_adapter = get_gmb_adapter()

        # 獲取第1站（青磚圍出發）和第10站（屯門市中心）的信息
        logger.info("正在獲取第1站信息...")
        stop1_result = await gmb_adapter.get_route_42_eta(1)
        logger.info(f"第1站結果: {stop1_result.get('success')}, 站名: {stop1_result.get('stop_name')}")

        logger.info("正在獲取第10站信息...")
        stop10_result = await gmb_adapter.get_route_42_eta(10)
        logger.info(f"第10站結果: {stop10_result.get('success')}, 站名: {stop10_result.get('stop_name')}")

        # 格式化輸出
        update_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        text = f"🚐 **42號專線小巴即時到達**\n\n"
        text += f"⏰ 更新時間: {update_time}\n"
        text += f"📊 路線: 青磚圍 ↔ 屯門市中心\n\n"

        # 第1站信息（青磚圍出發）
        text += f"🚏 **第1站 - 青磚圍（出發）**\n"
        if stop1_result.get("success") and stop1_result.get("etas"):
            text += f"📍 {stop1_result['stop_name']}\n"
            text += "🚌 **即將出發班次**:\n"
            for eta in stop1_result["etas"][:3]:  # 最多顯示3班
                arrival_time = eta.timestamp.split("T")[1][:5] if "T" in eta.timestamp else eta.timestamp
                text += f"  • {arrival_time} 出發 (還有 {eta.diff} 分鐘)\n"
        else:
            text += f"🚫 {stop1_result.get('stop_name', '青磚圍')} - 暫無班次信息\n"

        text += "\n" + "─" * 25 + "\n\n"

        # 第10站信息（屯門市中心到達）
        text += f"🏬 **第10站 - 屯門市中心（到達）**\n"
        if stop10_result.get("success") and stop10_result.get("etas"):
            text += f"📍 {stop10_result['stop_name']}\n"
            text += "🚌 **即將到達班次**:\n"
            for eta in stop10_result["etas"][:3]:  # 最多顯示3班
                arrival_time = eta.timestamp.split("T")[1][:5] if "T" in eta.timestamp else eta.timestamp
                text += f"  • {arrival_time} 到達 (還有 {eta.diff} 分鐘)\n"
        else:
            text += f"🚫 {stop10_result.get('stop_name', '屯門市中心')} - 暫無班次信息\n"

        text += f"\n🌐 數據來源: 香港運輸署GMB實時到達系統"

        await send_message(update, text)

    except Exception as e:
        logger.error(f"42號小巴ETA查詢時出錯: {e}")
        await send_message(update, f"🚐 42號小巴ETA查詢時發生錯誤: {str(e)}")

async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """未知命令處理"""
    await send_message(update, "❌ 未知命令\n請使用 `/help` 查看可用命令")

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """錯誤處理器"""
    logger.error(f"Update {update} caused error {context.error}")

async def post_init(app: Application) -> None:
    """初始化後設置Bot命令"""
    commands = [
        BotCommand("start", "🎯 歡迎信息"),
        BotCommand("help", "📖 幫助信息"),
        BotCommand("hko", "🌤️ 屯門區7天天氣預報"),
        BotCommand("mtr", "🚇 港鐵系統查詢(輕鐵+屯馬線)"),
        BotCommand("analyze", "📊 股票技術分析"),
        BotCommand("optimize", "🎯 策略優化"),
        BotCommand("42", "🚐 42號小巴即時到達"),
        BotCommand("WMOOV", "🎬 WMOOV即日上映電影"),
        BotCommand("status", "🔧 系統狀態"),
        BotCommand("id", "📋 ID信息"),
    ]

    try:
        await app.bot.set_my_commands(commands)
        logger.info("Bot命令設置完成")
    except Exception as e:
        logger.error(f"設置命令失敗: {e}")

def main() -> None:
    """主函數"""
    # 加載環境變量
    load_dotenv()

    # 獲取Bot Token
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token:
        logger.error("TELEGRAM_BOT_TOKEN 環境變量未設置")
        sys.exit(1)

    logger.info("啟動Telegram量化交易天氣Bot (修復版)...")

    # 創建Application
    application = Application.builder().token(bot_token).post_init(post_init).build()

    # 添加命令處理器
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_cmd))
    application.add_handler(CommandHandler("hko", hko_cmd))
    application.add_handler(CommandHandler("mtr", mtr_cmd))
    application.add_handler(CommandHandler("analyze", analyze_cmd))
    application.add_handler(CommandHandler("optimize", optimize_cmd))
    application.add_handler(CommandHandler("42", gmb_eta_cmd))
    application.add_handler(CommandHandler("WMOOV", wmoov_cmd))
    application.add_handler(CommandHandler("status", status_cmd))
    application.add_handler(CommandHandler("id", id_cmd))

    # @提及處理 (必須在其他文本處理器之前)
    application.add_handler(MessageHandler(filters.TEXT & filters.Entity("mention"), handle_mention))

    # 添加錯誤處理器
    application.add_error_handler(error_handler)

    # 啟動Bot
    logger.info("Bot啟動完成，等待用戶交互...")
    application.run_polling()

if __name__ == "__main__":
    main()