from javascript import require
import time

mineflayer = require('mineflayer')

print("🤖 [AI PvP] 마인크래프트 봇 연결을 시작합니다...")

# 봇 생성 설정
bot_options = {
    'host': 'localhost',
    'port': 25565,
    'version': '1.20.1'
}

bot_a = mineflayer.createBot({**bot_options, 'username': 'PvP_Bot_A'})
bot_b = mineflayer.createBot({**bot_options, 'username': 'PvP_Bot_B'})

# === 봇 A 이벤트 등록 (표준 .on 메서드 사용) ===
def on_spawn_a(*args):
    print("✨ [성공] Bot_A가 서버에 스폰되었습니다!")

def on_kicked_a(reason, *args):
    print(f"⚠️ Bot_A 튕김: {reason}")

bot_a.on('spawn', on_spawn_a)
bot_a.on('kicked', on_kicked_a)


# === 봇 B 이벤트 등록 (표준 .on 메서드 사용) ===
def on_spawn_b(*args):
    print("✨ [성공] Bot_B가 서버에 스폰되었습니다!")

def on_kicked_b(reason, *args):
    print(f"⚠️ Bot_B 튕김: {reason}")

bot_b.on('spawn', on_spawn_b)
bot_b.on('kicked', on_kicked_b)


# 무한 루프 유지
print("🚀 봇이 동작 중입니다. 종료하려면 Ctrl+C를 누르세요.")
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("🛑 스크립트를 종료합니다.")