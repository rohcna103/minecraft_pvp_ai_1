from javascript import require, On
import time

mineflayer = require('mineflayer')

print("🤖 [AI PvP] 이동 및 공격 제어가 포함된 학습 환경 구동 중...")

bot_options = {
    'host': 'localhost',
    'port': 25565,
    'version': '1.20.1'
}

bot_a = mineflayer.createBot({**bot_options, 'username': 'PvP_Bot_A'})
bot_b = mineflayer.createBot({**bot_options, 'username': 'PvP_Bot_B'})

class PvPEnvState:
    def __init__(self):
        self.bot_a_hp = 20
        self.bot_b_hp = 20
        self.score_a = 0
        self.score_b = 0

state = PvPEnvState()

@On(bot_a, 'spawn')
def on_spawn_a(*args):
    print("✨ Bot_A 준비 완료")

@On(bot_b, 'spawn')
def on_spawn_b(*args):
    print("✨ Bot_B 준비 완료")


# 봇 행동 제어 함수
def control_bot_behavior(actor_bot, target_entity):
    if not target_entity:
        # 상대를 찾지 못하면 이동 중지
        actor_bot.setControlState('forward', False)
        actor_bot.setControlState('sprint', False)
        return

    try:
        # 1. 시점 제어: 상대방의 눈높이를 바라보도록 설정 (y축 오프셋 1.5)
        pos = target_entity.get('position')
        if pos:
            target_pos = {'x': pos['x'], 'y': pos['y'] + 1.5, 'z': pos['z']}
            actor_bot.lookAt(target_pos, True)

        # 2. 이동 제어: 앞으로 전력 질주하며 접근
        actor_bot.setControlState('forward', True)
        actor_bot.setControlState('sprint', True)

        # 3. 공격 제어: 상대방과의 거리 계산 후 공격 범위(예: 3블록 이내)면 타격
        actor_bot_pos = actor_bot.entity.position if hasattr(actor_bot, 'entity') and actor_bot.entity else None
        if actor_bot_pos and pos:
            # 간단한 거리 계산
            dx = actor_bot_pos['x'] - pos['x']
            dy = actor_bot_pos['y'] - pos['y']
            dz = actor_bot_pos['z'] - pos['z']
            distance = (dx**2 + dy**2 + dz**2)**0.5

            if distance <= 3.0:
                actor_bot.attack(target_entity)

    except Exception as e:
        # 위치 정보 갱신 타이밍 차이로 발생하는 에러 방어
        pass


def training_loop():
    global state
    print("🚀 PvP 행동 제어 및 보상 루프가 시작되었습니다!")
    
    time.sleep(3) # 봇 스폰 안정화 대기

    while True:
        try:
            # 상대방 엔티티 탐색
            entity_b = bot_a.nearestEntity(lambda e: e and e.get('username') == 'PvP_Bot_B')
            entity_a = bot_b.nearestEntity(lambda e: e and e.get('username') == 'PvP_Bot_A')

            # 봇 A와 B의 행동 수행 (현재는 서로를 쫓아가며 공격하는 기본 규칙 적용)
            control_bot_behavior(bot_a, entity_b)
            control_bot_behavior(bot_b, entity_a)

            # 체력 변동 감지 및 보상 계산
            current_hp_b = bot_b.health if hasattr(bot_b, 'health') and bot_b.health is not None else 20
            current_hp_a = bot_a.health if hasattr(bot_a, 'health') and bot_a.health is not None else 20

            if current_hp_b < state.bot_b_hp:
                damage = state.bot_b_hp - current_hp_b
                state.score_a += damage * 5
                print(f"🎯 Bot_A 공격 적중! (+{damage * 5}점) | Bot_A 총점: {state.score_a}")
                state.bot_b_hp = current_hp_b

            if current_hp_a < state.bot_a_hp:
                damage = state.bot_a_hp - current_hp_a
                state.score_b += damage * 5
                print(f"🎯 Bot_B 공격 적중! (+{damage * 5}점) | Bot_B 총점: {state.score_b}")
                state.bot_a_hp = current_hp_a

            if current_hp_b <= 0:
                state.score_a += 100
                print(f"🏆 Bot_A 승리 (처치 보상 +100점)! 현재 점수: {state.score_a}")
                state.bot_b_hp = 20

            if current_hp_a <= 0:
                state.score_b += 100
                print(f"🏆 Bot_B 승리 (처치 보상 +100점)! 현재 점수: {state.score_b}")
                state.bot_a_hp = 20

            time.sleep(0.05) # 20Hz 주기로 제어 루프 실행

        except Exception as e:
            print(f"⚠️ 루프 에러: {e}")
            time.sleep(1)

if __name__ == '__main__':
    training_loop()