from javascript import require
import time
import os
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from pvp_env import PvPEnv

mineflayer = require('mineflayer')

print("🤖 [AI PvP] 마인크래프트 학습 서버 및 봇 메인 루프 순차 연결 중...")

bot_options = {
    'host': 'localhost',
    'port': 25565,
    'version': '1.20.1'
}

spawned_a = False
spawned_b = False

def on_spawn_a(*args):
    global spawned_a
    spawned_a = True
    print("✨ [성공] Bot_A 스폰 완료!")

def on_spawn_b(*args):
    global spawned_b
    spawned_b = True
    print("✨ [성공] Bot_B 스폰 완료!")

# 1. 봇 A 생성
print("⏳ [1/2] Bot_A 접속 시도 중...")
bot_a = mineflayer.createBot({**bot_options, 'username': 'PvP_Bot_A'})
bot_a.on('spawn', on_spawn_a)
bot_a.on('kicked', lambda reason, *args: print(f"⚠️ Bot_A 튕김: {reason}"))
bot_a.on('error', lambda err, *args: print(f"❌ Bot_A 오류: {err}"))

while not spawned_a:
    time.sleep(0.5)

print("⏳ 서버 안정화를 위해 2초 대기 중...")
time.sleep(2)

# 2. 봇 B 생성
print("⏳ [2/2] Bot_B 접속 시도 중...")
bot_b = mineflayer.createBot({**bot_options, 'username': 'PvP_Bot_B'})
bot_b.on('spawn', on_spawn_b)
bot_b.on('kicked', lambda reason, *args: print(f"⚠️ Bot_B 튕김: {reason}"))
bot_b.on('error', lambda err, *args: print(f"❌ Bot_B 오류: {err}"))

while not spawned_b:
    time.sleep(0.5)

print("🚀 두 봇 모두 스폰 완료! 공유 모델 듀얼 셀프 플레이 학습을 시작합니다.")

# 3. 환경 주입
env = PvPEnv(bot_instance=bot_a, target_bot_instance=bot_b)

# --- 💾 체크포인트 자동 저장 설정 ---
checkpoint_dir = "./models_checkpoint/"
os.makedirs(checkpoint_dir, exist_ok=True)

checkpoint_callback = CheckpointCallback(
    save_freq=1000, 
    save_path=checkpoint_dir, 
    name_prefix="pvp_model"
)
# ---------------------------------------------

model_path = "minecraft_pvp_ppo_model"

try:
    print(f"📂 기존 학습 모델({model_path}.zip)을 탐색 중...")
    if not os.path.exists(model_path + ".zip"):
        raise FileNotFoundError()
        
    model = PPO.load(model_path, env=env)
    print("🚀 기존 모델 로드 성공! 공유 모델 셀프 플레이 학습을 재개합니다.")
    
    # 🌟 봇 B가 공유 모델을 사용할 수 있도록 환경에 모델 주입
    env.model = model 
    
    while True:
        model.learn(total_timesteps=10000, reset_num_timesteps=False, callback=checkpoint_callback)
        model.save(model_path)
        print("💾 [자동 저장] 1만 스텝 단위 학습 완료 및 모델 백업. 학습을 계속합니다...")

except FileNotFoundError:
    print("⚠️ 저장된 기존 모델이 없습니다. 새 모델로 듀얼 셀프 플레이 학습을 시작합니다.")
    model = PPO(
        "MlpPolicy", 
        env, 
        verbose=1,            
        learning_rate=0.0003, 
        n_steps=2048,
        ent_coef=0.01
    )
    
    # 🌟 신규 모델도 환경에 주입
    env.model = model
    
    while True:
        model.learn(total_timesteps=10000, callback=checkpoint_callback)
        model.save(model_path)
        print("💾 [신규 저장] 1만 스텝 단위 학습 완료 및 모델 백업. 학습을 계속합니다...")

except KeyboardInterrupt:
    print("\n🛑 [학습 중단] 사용자에 의해 학습이 안전하게 중단되었습니다.")
    try:
        model.save(model_path)
        print("💾 현재까지의 최종 학습 모델 저장 완료!")
    except Exception:
        pass