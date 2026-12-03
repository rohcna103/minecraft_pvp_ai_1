import gymnasium as gym
from gymnasium import spaces
import numpy as np
import math
import time

class PvPEnv(gym.Env):
    """서버 커맨드 블록 동기화 및 즉시 부활에 맞춘 깔끔하고 가벼운 PvP 셀프 플레이 환경"""
    metadata = {'render_modes': ['human']}

    def __init__(self, bot_instance, target_bot_instance):
        super(PvPEnv, self).__init__()
        
        self.bot = bot_instance            # 봇 A (에이전트 1)
        self.target = target_bot_instance  # 봇 B (에이전트 2 - 동일 모델 공유)
        self.model = None                  # train.py에서 주입될 PPO 모델
        
        self.episode_steps = 0
        self.episode_count = 0
        
        # 데미지 부재 타이머 및 직전 체력 추적용 변수
        self.steps_since_last_damage = 0
        self.last_enemy_hp = 20.0

        # 행동 공간: 0(정지), 1(전진/걷기), 2(달리기), 3(좌회전), 4(우회전), 5(공격), 6(점프)
        self.action_space = spaces.Discrete(7)

        # 관측 공간: 5차원 실수형 벡터 [거리, 상대와의 각도차, 내체력, 상대체력, 더미]
        self.observation_space = spaces.Box(
            low=-180.0, high=180.0, shape=(5,), dtype=np.float32
        )

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        self.episode_count += 1
        print(f"\n🎮 [모의 전투 #{self.episode_count}] 새로운 라운드 시작")

        # 스텝 및 데미지 타이머 초기화
        self.episode_steps = 0
        self.steps_since_last_damage = 0
        
        try:
            # 양쪽 봇의 이동 및 제어 상태 초기화 (이전 판의 키 입력 찌꺼기 방지)
            for b in [self.bot, self.target]:
                if b is not None and hasattr(b, 'setControlState'):
                    b.setControlState('forward', False)
                    b.setControlState('sprint', False)
                    b.setControlState('jump', False)
                    b._last_jump_time = 0.0

            time.sleep(0.2)  # 서버 상태 정비 대기

            # 상대방 직전 체력 재설정
            self.last_enemy_hp = self._safe_get_health(self.target)

        except Exception:
            pass

        return self._get_observation_for(self.bot, self.target), {}

    def step(self, action):
        terminated = False
        truncated = False
        reward = 0.0

        try:
            if not self._is_bot_valid(self.bot) or not self._is_bot_valid(self.target):
                return np.zeros(5, dtype=np.float32), -1.0, True, False, {}

            self.episode_steps += 1

            # 1. 동시 행동 관측치 캡처 및 봇 B 행동 결정
            bot_obs = self._get_observation_for(self.bot, self.target)
            target_obs = self._get_observation_for(self.target, self.bot)
            target_action = self._get_model_action_from_obs(target_obs)

            # 2. 양쪽 봇 행동 동시 적용
            bot_reward_delta = self._apply_ai_action(self.bot, self.target, action)
            self._apply_ai_action(self.target, self.bot, target_action)

            # 3. 상대방 체력 변화 감지 (데미지 유무 확인)
            current_enemy_hp = self._safe_get_health(self.target)

            if current_enemy_hp < self.last_enemy_hp:
                # 상대에게 유효타 성공! 타이머 초기화 및 비례 보상
                self.steps_since_last_damage = 0
                damage_dealt = self.last_enemy_hp - current_enemy_hp
                reward += damage_dealt * 0.5 
            else:
                self.steps_since_last_damage += 1

            self.last_enemy_hp = current_enemy_hp

            # 4. 일정 시간(150스텝) 동안 데미지를 주지 못했다면 지루함 페널티 부여
            inactivity_penalty = 0.0
            if self.steps_since_last_damage > 150:
                inactivity_penalty = -0.02

            # 5. 사망 판정 (서버 커맨드 블록이 양쪽을 같이 처치하고 즉시 부활시키므로 에피소드만 종료)
            my_hp = self._safe_get_health(self.bot)
            enemy_hp = self._safe_get_health(self.target)

            if my_hp <= 0 or enemy_hp <= 0:
                terminated = True
                
                if my_hp <= 0:
                    reward -= 10.0
                else:
                    base_win_reward = 10.0
                    speed_bonus = max(0.0, 5.0 - (self.episode_steps * 0.01))
                    reward += (base_win_reward + speed_bonus)
            else:
                reward = -0.002 + bot_reward_delta + inactivity_penalty

            obs = self._get_observation_for(self.bot, self.target)

        except Exception as e:
            terminated = True
            obs = np.zeros(5, dtype=np.float32)
            reward = 0.0

        return obs, reward, terminated, truncated, {}

    def _is_bot_valid(self, bot_instance):
        try:
            if bot_instance is None:
                return False
            if not hasattr(bot_instance, 'entity') or bot_instance.entity is None:
                return False
            return True
        except Exception:
            return False

    def _safe_get_health(self, bot_instance):
        try:
            if bot_instance and hasattr(bot_instance, 'health') and bot_instance.health is not None:
                return float(bot_instance.health)
        except Exception:
            pass
        return 20.0

    def _get_observation_for(self, observer, target):
        default_obs = np.zeros(5, dtype=np.float32)
        try:
            if not self._is_bot_valid(observer) or not self._is_bot_valid(target):
                return default_obs

            my_pos = observer.entity.position
            enemy_pos = target.entity.position

            if not my_pos or not enemy_pos:
                return default_obs

            distance = float(my_pos.distanceTo(enemy_pos))

            dx = enemy_pos.x - my_pos.x
            dz = enemy_pos.z - my_pos.z
            target_yaw = math.atan2(-dx, -dz)
            current_yaw = observer.entity.yaw
            angle_diff = (target_yaw - current_yaw + math.pi) % (2 * math.pi) - math.pi

            my_hp = self._safe_get_health(observer)
            enemy_hp = self._safe_get_health(target)

            obs_array = np.array([distance, angle_diff, my_hp, enemy_hp, 0.0], dtype=np.float32)
            return np.reshape(obs_array, (5,))
        except Exception:
            return default_obs

    def _get_model_action_from_obs(self, obs_vector):
        try:
            if self.model is not None:
                action, _ = self.model.predict(obs_vector, deterministic=False)
                return int(action)
        except Exception:
            pass
        return 0

    def _apply_ai_action(self, bot, enemy, action):
        reward_delta = 0.0
        try:
            if not self._is_bot_valid(bot) or not self._is_bot_valid(enemy):
                return 0.0

            action_idx = int(action)

            # 1. 이동 및 달리기 제어
            if action_idx == 1:  # 일반 전진 (걷기)
                bot.setControlState('forward', True)
                bot.setControlState('sprint', False)
            elif action_idx == 2:  # 달리기 전진
                bot.setControlState('forward', True)
                bot.setControlState('sprint', True)
            else:
                bot.setControlState('forward', False)
                bot.setControlState('sprint', False)

            # 2. 회전 제어 (3: 좌회전, 4: 우회전)
            if action_idx == 3:
                bot.look(bot.entity.yaw + 0.15, 0, True)
            elif action_idx == 4:
                bot.look(bot.entity.yaw - 0.15, 0, True)

            # 3. 공격 제어 (5: 공격 - 실패 시 벌칙 없음)
            if action_idx == 5:
                my_pos = bot.entity.position
                enemy_pos = enemy.entity.position
                distance = my_pos.distanceTo(enemy_pos)

                dx = enemy_pos.x - my_pos.x
                dz = enemy_pos.z - my_pos.z
                target_yaw = math.atan2(-dx, -dz)
                current_yaw = bot.entity.yaw
                
                yaw_diff = abs((target_yaw - current_yaw + math.pi) % (2 * math.pi) - math.pi)

                if distance <= 3.5 and yaw_diff < 0.8:
                    bot.attack(enemy.entity)
                    reward_delta += 5.0

            # 4. 점프 제어 (6: 점프 - 1초 쿨타임 적용)
            if action_idx == 6:
                current_time = time.time()
                if not hasattr(bot, '_last_jump_time'):
                    bot._last_jump_time = 0.0

                if current_time - bot._last_jump_time >= 1.0:
                    bot.setControlState('jump', True)
                    bot._last_jump_time = current_time
                else:
                    bot.setControlState('jump', False)
            else:
                bot.setControlState('jump', False)

        except Exception:
            pass

        return reward_delta