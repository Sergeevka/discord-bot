import sqlite3
import json
from datetime import datetime, timedelta
import logging
import os

# Настройка логгирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path="moderation.db"):
        """Инициализация базы данных"""
        self.db_path = db_path
        self.connection = None
        self.cursor = None
        self.init_database()

    def connect(self):
        """Подключение к базе данных"""
        try:
            self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
            self.connection.row_factory = sqlite3.Row
            self.cursor = self.connection.cursor()
            logger.info(f"✅ Подключено к базе данных: {self.db_path}")
        except Exception as e:
            logger.error(f"❌ Ошибка подключения к БД: {e}")
            raise

    def init_database(self):
        """Инициализация всех таблиц"""
        try:
            self.connect()

            # ========== ТАБЛИЦЫ ДЛЯ ПРИВАТНЫХ КАНАЛОВ ==========

            # 1. Приватные каналы
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS private_channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER NOT NULL,
                    channel_id INTEGER NOT NULL UNIQUE,
                    owner_id INTEGER NOT NULL,
                    channel_name TEXT NOT NULL,
                    channel_type TEXT DEFAULT 'voice',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    deleted_at TIMESTAMP NULL
                )
            ''')

            # ========== ТАБЛИЦЫ ДЛЯ МОДЕРАЦИИ ==========

            # 2. Участники сервера
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS members (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL,
                    display_name TEXT,
                    avatar_url TEXT,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    messages_count INTEGER DEFAULT 0,
                    warnings_count INTEGER DEFAULT 0,
                    total_warns INTEGER DEFAULT 0,
                    is_active BOOLEAN DEFAULT 1,
                    notes TEXT DEFAULT '',
                    guild_id INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 3. Основные предупреждения (warns)
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS warns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    severity INTEGER DEFAULT 1,
                    points INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 4. Муты (текстовые)
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS mutes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    is_active BOOLEAN DEFAULT 1,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 5. Голосовые муты
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS voice_mutes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    is_active BOOLEAN DEFAULT 1,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 6. Баны
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS bans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    duration_days INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 7. Кики
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS kicks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 8. Наказания (общая таблица)
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS punishments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    punishment_type TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    duration_seconds INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # ========== ТАБЛИЦЫ ДЛЯ ТОРГОВЫХ ПЛОЩАДОК ==========

            # 9. Заявки на ТП
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tp_applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    category TEXT NOT NULL,
                    server_number TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    price TEXT,
                    contact_info TEXT,
                    image_urls TEXT,
                    status TEXT DEFAULT 'pending',
                    moderator_id INTEGER,
                    moderator_name TEXT,
                    decision_reason TEXT,
                    moderation_message_id INTEGER,
                    published_message_id INTEGER,
                    published_channel_id INTEGER,
                    published_thread_id INTEGER,
                    views_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # ========== ТАБЛИЦЫ ДЛЯ ПРЕДУПРЕЖДЕНИЙ ==========

            # 10. Предупреждения о нарушениях профиля
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS profile_warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    violation_field TEXT NOT NULL,
                    violation_details TEXT NOT NULL,
                    warning_message TEXT NOT NULL,
                    warning_channel_id INTEGER NOT NULL,
                    warning_message_id INTEGER,
                    log_channel_id INTEGER,
                    log_message_id INTEGER,
                    time_limit_minutes INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    status TEXT DEFAULT 'pending',
                    user_notified BOOLEAN DEFAULT 0,
                    auto_action TEXT,
                    action_taken BOOLEAN DEFAULT 0,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 11. История нарушений профиля
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS profile_violation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    warning_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    violation_field TEXT NOT NULL,
                    old_value TEXT,
                    new_value TEXT,
                    action TEXT NOT NULL,
                    moderator_action TEXT,
                    points_added INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    guild_id INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(warning_id) REFERENCES profile_warnings(id)
                )
            ''')

            # ========== СИСТЕМА ЛОГОВ ==========

            # 12. Логи действий
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS action_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    username TEXT,
                    action_type TEXT NOT NULL,
                    action_details TEXT NOT NULL,
                    target_id INTEGER,
                    target_name TEXT,
                    channel_id INTEGER,
                    message_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 13. Логи модерации
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS moderation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_id INTEGER NOT NULL,
                    target_name TEXT NOT NULL,
                    reason TEXT,
                    duration TEXT,
                    channel_id INTEGER,
                    message_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # 14. Логи торговых операций
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS trade_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER,
                    deal_id INTEGER,
                    action TEXT NOT NULL,
                    user_id INTEGER,
                    username TEXT,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    guild_id INTEGER NOT NULL DEFAULT 0
                )
            ''')

            # ========== СИСТЕМА СТАТИСТИКИ ==========

            # 15. Статистика сервера
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS server_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER NOT NULL,
                    stat_date DATE NOT NULL,
                    total_members INTEGER DEFAULT 0,
                    active_members INTEGER DEFAULT 0,
                    new_members INTEGER DEFAULT 0,
                    left_members INTEGER DEFAULT 0,
                    total_messages INTEGER DEFAULT 0,
                    total_applications INTEGER DEFAULT 0,
                    approved_applications INTEGER DEFAULT 0,
                    total_deals INTEGER DEFAULT 0,
                    completed_deals INTEGER DEFAULT 0,
                    total_warns INTEGER DEFAULT 0,
                    total_mutes INTEGER DEFAULT 0,
                    total_bans INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(guild_id, stat_date)
                )
            ''')

            # 16. Статистика пользователей
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    guild_id INTEGER NOT NULL,
                    stat_date DATE NOT NULL,
                    messages_sent INTEGER DEFAULT 0,
                    applications_submitted INTEGER DEFAULT 0,
                    applications_approved INTEGER DEFAULT 0,
                    deals_made INTEGER DEFAULT 0,
                    warnings_received INTEGER DEFAULT 0,
                    time_in_voice INTEGER DEFAULT 0,
                    reputation_change INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, guild_id, stat_date)
                )
            ''')

            # 17. Статистика модераторов
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS moderator_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    moderator_id INTEGER NOT NULL,
                    moderator_name TEXT NOT NULL,
                    guild_id INTEGER NOT NULL,
                    stat_date DATE NOT NULL,
                    warns_issued INTEGER DEFAULT 0,
                    mutes_issued INTEGER DEFAULT 0,
                    bans_issued INTEGER DEFAULT 0,
                    kicks_issued INTEGER DEFAULT 0,
                    applications_processed INTEGER DEFAULT 0,
                    reports_handled INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(moderator_id, guild_id, stat_date)
                )
            ''')

            # ========== ИНДЕКСЫ ==========

            indexes = [
                # Индексы для приватных каналов
                ('idx_private_channels_channel_id', 'private_channels(channel_id)'),
                ('idx_private_channels_owner_id', 'private_channels(owner_id)'),
                ('idx_private_channels_guild_id', 'private_channels(guild_id)'),
                ('idx_private_channels_deleted', 'private_channels(deleted_at)'),

                # Индексы для участников
                ('idx_members_user_id', 'members(user_id)'),
                ('idx_members_guild_id', 'members(guild_id)'),
                ('idx_members_active', 'members(is_active)'),

                # Индексы для наказаний
                ('idx_punishments_user_id', 'punishments(user_id)'),
                ('idx_punishments_active', 'punishments(is_active)'),
                ('idx_punishments_type', 'punishments(punishment_type)'),
                ('idx_punishments_guild', 'punishments(guild_id)'),

                # Индексы для ТП заявок
                ('idx_tp_applications_user_id', 'tp_applications(user_id)'),
                ('idx_tp_applications_status', 'tp_applications(status)'),
                ('idx_tp_applications_category', 'tp_applications(category)'),
                ('idx_tp_applications_server', 'tp_applications(server_number)'),
                ('idx_tp_applications_created', 'tp_applications(created_at)'),
                ('idx_tp_applications_guild', 'tp_applications(guild_id)'),

                # Индексы для предупреждений
                ('idx_warns_user_id', 'warns(user_id)'),
                ('idx_warns_active', 'warns(is_active)'),
                ('idx_warns_guild', 'warns(guild_id)'),

                # Индексы для мутов
                ('idx_mutes_user_id', 'mutes(user_id)'),
                ('idx_mutes_active', 'mutes(is_active)'),
                ('idx_mutes_expires', 'mutes(expires_at)'),
                ('idx_mutes_guild', 'mutes(guild_id)'),

                ('idx_voice_mutes_user_id', 'voice_mutes(user_id)'),
                ('idx_voice_mutes_active', 'voice_mutes(is_active)'),
                ('idx_voice_mutes_expires', 'voice_mutes(expires_at)'),
                ('idx_voice_mutes_guild', 'voice_mutes(guild_id)'),

                # Индексы для банов
                ('idx_bans_user_id', 'bans(user_id)'),
                ('idx_bans_active', 'bans(is_active)'),
                ('idx_bans_guild', 'bans(guild_id)'),

                # Индексы для предупреждений профиля
                ('idx_profile_warnings_user', 'profile_warnings(user_id)'),
                ('idx_profile_warnings_status', 'profile_warnings(status)'),
                ('idx_profile_warnings_expires', 'profile_warnings(expires_at)'),
                ('idx_profile_warnings_guild', 'profile_warnings(guild_id)'),

                # Индексы для логов
                ('idx_action_logs_user', 'action_logs(user_id)'),
                ('idx_action_logs_time', 'action_logs(created_at)'),
                ('idx_moderation_logs_mod', 'moderation_logs(moderator_id)'),
                ('idx_moderation_logs_target', 'moderation_logs(target_id)'),
                ('idx_moderation_logs_guild', 'moderation_logs(guild_id)'),

                # Индексы для статистики
                ('idx_server_stats_date', 'server_stats(stat_date)'),
                ('idx_user_stats_user_date', 'user_stats(user_id, stat_date)'),
                ('idx_moderator_stats_mod_date', 'moderator_stats(moderator_id, stat_date)'),
            ]

            for idx_name, idx_table in indexes:
                try:
                    self.cursor.execute(f'CREATE INDEX IF NOT EXISTS {idx_name} ON {idx_table}')
                except Exception as e:
                    logger.warning(f"Не удалось создать индекс {idx_name}: {e}")

            self.connection.commit()
            logger.info("✅ Все таблицы базы данных успешно инициализированы")

        except Exception as e:
            logger.error(f"❌ Ошибка инициализации БД: {e}")
            if self.connection:
                self.connection.rollback()
            raise

    # ============ МЕТОДЫ ДЛЯ ПРИВАТНЫХ КАНАЛОВ ============

    def add_private_channel(self, guild_id, channel_id, owner_id, channel_name, channel_type="voice"):
        """Добавить приватный канал в базу"""
        try:
            self.cursor.execute('''
                INSERT INTO private_channels 
                (guild_id, channel_id, owner_id, channel_name, channel_type)
                VALUES (?, ?, ?, ?, ?)
            ''', (guild_id, channel_id, owner_id, channel_name, channel_type))

            self.connection.commit()
            logger.info(f"✅ Приватный канал добавлен: {channel_id} (владелец: {owner_id})")
            return True

        except sqlite3.IntegrityError:
            # Если канал уже существует, обновляем
            try:
                self.cursor.execute('''
                    UPDATE private_channels 
                    SET owner_id = ?, channel_name = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE channel_id = ?
                ''', (owner_id, channel_name, channel_id))

                self.connection.commit()
                logger.info(f"✅ Приватный канал обновлен: {channel_id}")
                return True
            except Exception as e:
                logger.error(f"❌ Ошибка обновления приватного канала: {e}")
                if self.connection:
                    self.connection.rollback()
                return False

        except Exception as e:
            logger.error(f"❌ Ошибка добавления приватного канала: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def delete_private_channel(self, channel_id):
        """Удалить приватный канал из базы"""
        try:
            self.cursor.execute('DELETE FROM private_channels WHERE channel_id = ?', (channel_id,))
            self.connection.commit()

            logger.info(f"✅ Приватный канал удален из БД: {channel_id}")
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка удаления приватного канала: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def update_private_channel(self, channel_id, channel_name=None, new_owner_id=None):
        """Обновить информацию о приватном канале"""
        try:
            updates = []
            params = []

            if channel_name:
                updates.append("channel_name = ?")
                params.append(channel_name)

            if new_owner_id is not None:
                updates.append("owner_id = ?")
                params.append(new_owner_id)

            if not updates:
                return False

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(channel_id)

            query = f'''
                UPDATE private_channels 
                SET {', '.join(updates)}
                WHERE channel_id = ?
            '''

            self.cursor.execute(query, params)
            self.connection.commit()

            logger.info(f"✅ Приватный канал обновлен: {channel_id}")
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка обновления приватного канала: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def get_private_channel_by_id(self, channel_id):
        """Получить приватный канал по ID"""
        try:
            self.cursor.execute('SELECT * FROM private_channels WHERE channel_id = ?', (channel_id,))
            result = self.cursor.fetchone()
            return dict(result) if result else None

        except Exception as e:
            logger.error(f"❌ Ошибка получения приватного канала: {e}")
            return None

    def get_private_channels_by_owner(self, owner_id, guild_id=0):
        """Получить приватные каналы пользователя"""
        try:
            query = '''
                SELECT * FROM private_channels 
                WHERE owner_id = ? 
                AND guild_id = ?
                AND deleted_at IS NULL
                ORDER BY created_at DESC
            '''
            self.cursor.execute(query, (owner_id, guild_id))

            return [dict(row) for row in self.cursor.fetchall()]

        except Exception as e:
            logger.error(f"❌ Ошибка получения приватных каналов пользователя: {e}")
            return []

    def get_active_private_channels(self, guild_id=0):
        """Получить активные приватные каналы"""
        try:
            query = '''
                SELECT * FROM private_channels 
                WHERE guild_id = ? 
                AND deleted_at IS NULL
                ORDER BY created_at DESC
            '''
            self.cursor.execute(query, (guild_id,))

            return [dict(row) for row in self.cursor.fetchall()]

        except Exception as e:
            logger.error(f"❌ Ошибка получения активных приватных каналов: {e}")
            return []

    def get_private_channel_owner(self, channel_id):
        """Получить владельца приватного канала"""
        try:
            self.cursor.execute('SELECT owner_id FROM private_channels WHERE channel_id = ?', (channel_id,))
            result = self.cursor.fetchone()
            return result['owner_id'] if result else None

        except Exception as e:
            logger.error(f"❌ Ошибка получения владельца канала: {e}")
            return None

    def mark_private_channel_deleted(self, channel_id):
        """Пометить приватный канал как удаленный"""
        try:
            self.cursor.execute('''
                UPDATE private_channels 
                SET deleted_at = CURRENT_TIMESTAMP 
                WHERE channel_id = ?
            ''', (channel_id,))

            self.connection.commit()
            logger.info(f"✅ Приватный канал помечен как удаленный: {channel_id}")
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка пометки канала как удаленного: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    # ============ МЕТОДЫ ДЛЯ УЧАСТНИКОВ ============

    def add_or_update_member(self, user_id, username, display_name=None,
                             avatar_url=None, guild_id=0):
        """Добавление или обновление участника"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM members 
                WHERE user_id = ? AND guild_id = ?
            ''', (user_id, guild_id))

            exists = self.cursor.fetchone()

            if exists:
                self.cursor.execute('''
                    UPDATE members 
                    SET username = ?, display_name = ?, avatar_url = ?,
                        last_seen = ?, is_active = 1, updated_at = ?
                    WHERE user_id = ? AND guild_id = ?
                ''', (username, display_name or username, avatar_url,
                      current_time, current_time, user_id, guild_id))
            else:
                self.cursor.execute('''
                    INSERT INTO members 
                    (user_id, username, display_name, avatar_url, 
                     joined_at, last_seen, guild_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, username, display_name or username, avatar_url,
                      current_time, current_time, guild_id))

            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка обновления участника: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def get_member(self, user_id, guild_id=0):
        """Получение информации об участнике"""
        try:
            self.cursor.execute('SELECT * FROM members WHERE user_id = ? AND guild_id = ?', (user_id, guild_id))
            result = self.cursor.fetchone()
            return dict(result) if result else None
        except Exception as e:
            logger.error(f"❌ Ошибка получения участника: {e}")
            return None

    def get_all_members(self, guild_id=0, limit=1000):
        """Получение всех участников"""
        try:
            self.cursor.execute('''
                SELECT * FROM members 
                WHERE guild_id = ?
                ORDER BY username ASC
                LIMIT ?
            ''', (guild_id, limit))
            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения участников: {e}")
            return []

    def get_member_count(self, guild_id=0):
        """Получение количества участников"""
        try:
            self.cursor.execute('SELECT COUNT(*) as count FROM members WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            return result['count'] if result else 0
        except Exception as e:
            logger.error(f"❌ Ошибка получения количества участников: {e}")
            return 0

    def get_active_members_count(self, guild_id=0):
        """Получение количества активных участников"""
        try:
            self.cursor.execute('SELECT COUNT(*) as count FROM members WHERE guild_id = ? AND is_active = 1',
                                (guild_id,))
            result = self.cursor.fetchone()
            return result['count'] if result else 0
        except Exception as e:
            logger.error(f"❌ Ошибка получения количества активных участников: {e}")
            return 0

    # ============ МЕТОДЫ ДЛЯ ПРЕДУПРЕЖДЕНИЙ (WARNS) ============

    def add_warn(self, user_id, username, moderator_id, moderator_name,
                 reason, severity=1, points=1, duration_seconds=None, guild_id=0):
        """Добавление предупреждения"""
        try:
            expires_at = None
            if duration_seconds:
                expires_at = (datetime.now() + timedelta(seconds=duration_seconds)).strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                INSERT INTO warns 
                (user_id, username, moderator_id, moderator_name, reason,
                 severity, points, expires_at, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, reason,
                  severity, points, expires_at, guild_id))

            warn_id = self.cursor.lastrowid

            # Также добавляем в общую таблицу наказаний
            self.add_punishment(
                user_id=user_id,
                username=username,
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                punishment_type='warn',
                reason=reason,
                duration_seconds=duration_seconds,
                guild_id=guild_id
            )

            # Обновляем счетчик предупреждений у пользователя
            self.cursor.execute('''
                UPDATE members 
                SET warnings_count = warnings_count + 1,
                    total_warns = total_warns + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND guild_id = ?
            ''', (user_id, guild_id))

            # Обновляем статистику модератора
            self.update_moderator_stats(moderator_id, moderator_name, guild_id, {'warns_issued': 1})

            self.connection.commit()
            return warn_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления предупреждения: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def get_active_warns(self, user_id, guild_id=0):
        """Получение активных предупреждений"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM warns 
                WHERE user_id = ? 
                AND guild_id = ?
                AND is_active = 1
                AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY created_at DESC
            ''', (user_id, guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения предупреждений: {e}")
            return []

    def get_warns_history(self, user_id, limit=10, guild_id=0):
        """Получение истории предупреждений"""
        try:
            self.cursor.execute('''
                SELECT * FROM warns 
                WHERE user_id = ? AND guild_id = ?
                ORDER BY created_at DESC 
                LIMIT ?
            ''', (user_id, guild_id, limit))
            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения истории: {e}")
            return []

    def deactivate_warn(self, warn_id):
        """Деактивация предупреждения"""
        try:
            self.cursor.execute('SELECT user_id, guild_id FROM warns WHERE id = ?', (warn_id,))
            result = self.cursor.fetchone()

            if result:
                user_id = result['user_id']
                guild_id = result['guild_id']

                self.cursor.execute('''
                    UPDATE warns 
                    SET is_active = 0 
                    WHERE id = ? AND is_active = 1
                ''', (warn_id,))

                self.cursor.execute('''
                    UPDATE members 
                    SET warnings_count = CASE WHEN warnings_count > 0 THEN warnings_count - 1 ELSE 0 END
                    WHERE user_id = ? AND guild_id = ?
                ''', (user_id, guild_id))

                self.connection.commit()
                return True
            return False

        except Exception as e:
            logger.error(f"❌ Ошибка деактивации предупреждения: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    # ============ МЕТОДЫ ДЛЯ МУТОВ ============

    def add_mute(self, user_id, username, moderator_id, moderator_name,
                 reason, duration_seconds, guild_id=0):
        """Добавление мута"""
        try:
            expires_at = (datetime.now() + timedelta(seconds=duration_seconds)).strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                INSERT INTO mutes 
                (user_id, username, moderator_id, moderator_name, reason,
                 duration_seconds, expires_at, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, reason,
                  duration_seconds, expires_at, guild_id))

            mute_id = self.cursor.lastrowid

            # Также добавляем в общую таблицу наказаний
            self.add_punishment(
                user_id=user_id,
                username=username,
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                punishment_type='mute',
                reason=reason,
                duration_seconds=duration_seconds,
                guild_id=guild_id
            )

            # Обновляем статистику модератора
            self.update_moderator_stats(moderator_id, moderator_name, guild_id, {'mutes_issued': 1})

            self.connection.commit()
            return mute_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления мута: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def get_active_mutes(self, user_id=None, guild_id=0):
        """Получение активных мутов"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            if user_id:
                self.cursor.execute('''
                    SELECT * FROM mutes 
                    WHERE user_id = ? 
                    AND guild_id = ?
                    AND is_active = 1
                    AND expires_at > ?
                    ORDER BY expires_at ASC
                ''', (user_id, guild_id, current_time))
            else:
                self.cursor.execute('''
                    SELECT * FROM mutes 
                    WHERE guild_id = ?
                    AND is_active = 1
                    AND expires_at > ?
                    ORDER BY expires_at ASC
                ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения мутов: {e}")
            return []

    def get_expired_mutes(self, guild_id=0):
        """Получение истекших мутов"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM mutes 
                WHERE guild_id = ?
                AND is_active = 1
                AND expires_at <= ?
                ORDER BY expires_at ASC
            ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения истекших мутов: {e}")
            return []

    def deactivate_mute(self, mute_id):
        """Деактивация мута"""
        try:
            self.cursor.execute('''
                UPDATE mutes 
                SET is_active = 0 
                WHERE id = ? AND is_active = 1
            ''', (mute_id,))

            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка деактивации мута: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    # ============ МЕТОДЫ ДЛЯ ГОЛОСОВЫХ МУТОВ ============

    def add_voice_mute(self, user_id, username, moderator_id, moderator_name,
                       reason, duration_seconds, guild_id=0):
        """Добавление голосового мута"""
        try:
            expires_at = (datetime.now() + timedelta(seconds=duration_seconds)).strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                INSERT INTO voice_mutes 
                (user_id, username, moderator_id, moderator_name, reason,
                 duration_seconds, expires_at, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, reason,
                  duration_seconds, expires_at, guild_id))

            vmute_id = self.cursor.lastrowid

            # Также добавляем в общую таблицу наказаний
            self.add_punishment(
                user_id=user_id,
                username=username,
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                punishment_type='voice_mute',
                reason=reason,
                duration_seconds=duration_seconds,
                guild_id=guild_id
            )

            # Обновляем статистику модератора
            self.update_moderator_stats(moderator_id, moderator_name, guild_id, {'mutes_issued': 1})

            self.connection.commit()
            return vmute_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления голосового мута: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def get_active_voice_mutes(self, user_id=None, guild_id=0):
        """Получение активных голосовых мутов"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            if user_id:
                self.cursor.execute('''
                    SELECT * FROM voice_mutes 
                    WHERE user_id = ? 
                    AND guild_id = ?
                    AND is_active = 1
                    AND expires_at > ?
                    ORDER BY expires_at ASC
                ''', (user_id, guild_id, current_time))
            else:
                self.cursor.execute('''
                    SELECT * FROM voice_mutes 
                    WHERE guild_id = ?
                    AND is_active = 1
                    AND expires_at > ?
                    ORDER BY expires_at ASC
                ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения голосовых мутов: {e}")
            return []

    def get_expired_voice_mutes(self, guild_id=0):
        """Получение истекших голосовых мутов"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM voice_mutes 
                WHERE guild_id = ?
                AND is_active = 1
                AND expires_at <= ?
                ORDER BY expires_at ASC
            ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения истекших голосовых мутов: {e}")
            return []

    # ============ МЕТОДЫ ДЛЯ БАНОВ ============

    def add_ban(self, user_id, username, moderator_id, moderator_name,
                reason, duration_days=None, guild_id=0):
        """Добавление бана"""
        try:
            expires_at = None
            if duration_days:
                expires_at = (datetime.now() + timedelta(days=duration_days)).strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                INSERT INTO bans 
                (user_id, username, moderator_id, moderator_name, reason,
                 duration_days, expires_at, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, reason,
                  duration_days, expires_at, guild_id))

            ban_id = self.cursor.lastrowid

            # Также добавляем в общую таблицу наказаний
            self.add_punishment(
                user_id=user_id,
                username=username,
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                punishment_type='ban',
                reason=reason,
                duration_seconds=duration_days * 86400 if duration_days else None,
                guild_id=guild_id
            )

            # Обновляем статистику модератора
            self.update_moderator_stats(moderator_id, moderator_name, guild_id, {'bans_issued': 1})

            self.connection.commit()
            return ban_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления бана: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def get_expired_bans(self, guild_id=0):
        """Получение истекших банов"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM bans 
                WHERE guild_id = ?
                AND is_active = 1
                AND expires_at IS NOT NULL
                AND expires_at <= ?
                ORDER BY expires_at ASC
            ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения истекших банов: {e}")
            return []

    def deactivate_ban(self, ban_id):
        """Деактивация бана"""
        try:
            self.cursor.execute('''
                UPDATE bans 
                SET is_active = 0 
                WHERE id = ? AND is_active = 1
            ''', (ban_id,))

            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка деактивации бана: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def get_ban_by_user_id(self, user_id, guild_id=0):
        """Получение активного бана по ID пользователя"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM bans 
                WHERE user_id = ? 
                AND guild_id = ?
                AND is_active = 1
                AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY created_at DESC
                LIMIT 1
            ''', (user_id, guild_id, current_time))

            result = self.cursor.fetchone()
            return dict(result) if result else None
        except Exception as e:
            logger.error(f"❌ Ошибка получения бана: {e}")
            return None

    # ============ МЕТОДЫ ДЛЯ КИКОВ ============

    def add_kick(self, user_id, username, moderator_id, moderator_name,
                 reason, guild_id=0):
        """Добавление кика"""
        try:
            self.cursor.execute('''
                INSERT INTO kicks 
                (user_id, username, moderator_id, moderator_name, reason, guild_id)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, reason, guild_id))

            kick_id = self.cursor.lastrowid

            # Также добавляем в общую таблицу наказаний
            self.add_punishment(
                user_id=user_id,
                username=username,
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                punishment_type='kick',
                reason=reason,
                duration_seconds=None,
                guild_id=guild_id
            )

            # Обновляем статистику модератора
            self.update_moderator_stats(moderator_id, moderator_name, guild_id, {'kicks_issued': 1})

            self.connection.commit()
            return kick_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления кика: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    # ============ ОБЩИЕ МЕТОДЫ ДЛЯ НАКАЗАНИЙ ============

    def add_punishment(self, user_id, username, moderator_id, moderator_name,
                       punishment_type, reason, duration_seconds=None, guild_id=0):
        """Добавление наказания в общую таблицу"""
        try:
            expires_at = None
            if duration_seconds:
                expires_at = (datetime.now() + timedelta(seconds=duration_seconds)).strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                INSERT INTO punishments 
                (user_id, username, moderator_id, moderator_name, punishment_type,
                 reason, duration_seconds, expires_at, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, punishment_type,
                  reason, duration_seconds, expires_at, guild_id))

            self.connection.commit()
            return self.cursor.lastrowid

        except Exception as e:
            logger.error(f"❌ Ошибка добавления наказания: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def get_punishment_history(self, user_id, limit=20, guild_id=0):
        """Получение истории наказаний пользователя"""
        try:
            self.cursor.execute('''
                SELECT * FROM punishments 
                WHERE user_id = ? AND guild_id = ?
                ORDER BY created_at DESC 
                LIMIT ?
            ''', (user_id, guild_id, limit))
            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения истории наказаний: {e}")
            return []

    def get_user_punishments_summary(self, user_id, guild_id=0):
        """Получение сводки наказаний пользователя"""
        try:
            summary = {
                'total_warns': 0,
                'active_warns': 0,
                'total_mutes': 0,
                'active_mutes': 0,
                'total_bans': 0,
                'active_bans': 0,
                'total_kicks': 0
            }

            # Предупреждения
            self.cursor.execute('SELECT COUNT(*) as count FROM warns WHERE user_id = ? AND guild_id = ?',
                                (user_id, guild_id))
            result = self.cursor.fetchone()
            summary['total_warns'] = result['count'] if result else 0

            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.cursor.execute('''
                SELECT COUNT(*) as count FROM warns 
                WHERE user_id = ? AND guild_id = ? AND is_active = 1
                AND (expires_at IS NULL OR expires_at > ?)
            ''', (user_id, guild_id, current_time))
            result = self.cursor.fetchone()
            summary['active_warns'] = result['count'] if result else 0

            # Муты
            self.cursor.execute('SELECT COUNT(*) as count FROM mutes WHERE user_id = ? AND guild_id = ?',
                                (user_id, guild_id))
            result = self.cursor.fetchone()
            summary['total_mutes'] = result['count'] if result else 0

            self.cursor.execute('''
                SELECT COUNT(*) as count FROM mutes 
                WHERE user_id = ? AND guild_id = ? AND is_active = 1
                AND expires_at > ?
            ''', (user_id, guild_id, current_time))
            result = self.cursor.fetchone()
            summary['active_mutes'] = result['count'] if result else 0

            # Голосовые муты
            self.cursor.execute('SELECT COUNT(*) as count FROM voice_mutes WHERE user_id = ? AND guild_id = ?',
                                (user_id, guild_id))
            result = self.cursor.fetchone()
            summary['total_voice_mutes'] = result['count'] if result else 0

            self.cursor.execute('''
                SELECT COUNT(*) as count FROM voice_mutes 
                WHERE user_id = ? AND guild_id = ? AND is_active = 1
                AND expires_at > ?
            ''', (user_id, guild_id, current_time))
            result = self.cursor.fetchone()
            summary['active_voice_mutes'] = result['count'] if result else 0

            # Баны
            self.cursor.execute('SELECT COUNT(*) as count FROM bans WHERE user_id = ? AND guild_id = ?',
                                (user_id, guild_id))
            result = self.cursor.fetchone()
            summary['total_bans'] = result['count'] if result else 0

            self.cursor.execute('''
                SELECT COUNT(*) as count FROM bans 
                WHERE user_id = ? AND guild_id = ? AND is_active = 1
                AND (expires_at IS NULL OR expires_at > ?)
            ''', (user_id, guild_id, current_time))
            result = self.cursor.fetchone()
            summary['active_bans'] = result['count'] if result else 0

            # Кики
            self.cursor.execute('SELECT COUNT(*) as count FROM kicks WHERE user_id = ? AND guild_id = ?',
                                (user_id, guild_id))
            result = self.cursor.fetchone()
            summary['total_kicks'] = result['count'] if result else 0

            return summary

        except Exception as e:
            logger.error(f"❌ Ошибка получения сводки наказаний: {e}")
            return {}

    # ============ МЕТОДЫ ДЛЯ ТП ЗАЯВОК ============

    def add_tp_application(self, user_id, username, category, server_number,
                           title, description, price=None, contact_info=None,
                           image_urls=None, guild_id=0):
        """Добавление заявки на ТП"""
        try:
            expires_at = datetime.now() + timedelta(days=30)

            image_urls_json = json.dumps(image_urls) if image_urls else None

            self.cursor.execute('''
                INSERT INTO tp_applications 
                (user_id, username, category, server_number, title, description,
                 price, contact_info, image_urls, expires_at, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, category, server_number, title, description,
                  price, contact_info, image_urls_json,
                  expires_at.strftime('%Y-%m-%d %H:%M:%S'), guild_id))

            app_id = self.cursor.lastrowid

            # Обновляем статистику пользователя
            self.cursor.execute('''
                INSERT OR IGNORE INTO user_stats 
                (user_id, username, guild_id, stat_date, applications_submitted)
                VALUES (?, ?, ?, DATE('now'), 0)
            ''', (user_id, username, guild_id))

            self.cursor.execute('''
                UPDATE user_stats 
                SET applications_submitted = applications_submitted + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND guild_id = ? AND stat_date = DATE('now')
            ''', (user_id, guild_id))

            # Обновляем общую статистику
            self.update_server_stats(guild_id, {'total_applications': 1})

            self.connection.commit()

            # Логируем создание заявки
            self.add_trade_log(
                action='application_created',
                application_id=app_id,
                user_id=user_id,
                username=username,
                details=f"Категория: {category}, Сервер: {server_number}",
                guild_id=guild_id
            )

            return app_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления заявки ТП: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def get_tp_application(self, app_id):
        """Получение заявки ТП по ID"""
        try:
            self.cursor.execute('SELECT * FROM tp_applications WHERE id = ?', (app_id,))
            result = self.cursor.fetchone()

            if result:
                app = dict(result)
                if app.get('image_urls'):
                    try:
                        app['image_urls'] = json.loads(app['image_urls'])
                    except:
                        app['image_urls'] = []
                else:
                    app['image_urls'] = []

                return app

            return None

        except Exception as e:
            logger.error(f"❌ Ошибка получения заявки: {e}")
            return None

    def update_tp_application_status(self, app_id, status, moderator_id=None,
                                     moderator_name=None, decision_reason=None,
                                     published_message_id=None, published_channel_id=None,
                                     published_thread_id=None):
        """Обновление статуса заявки ТП"""
        try:
            updates = ["status = ?", "updated_at = CURRENT_TIMESTAMP"]
            params = [status]

            if moderator_id is not None:
                updates.append("moderator_id = ?")
                params.append(moderator_id)

            if moderator_name is not None:
                updates.append("moderator_name = ?")
                params.append(moderator_name)

            if decision_reason is not None:
                updates.append("decision_reason = ?")
                params.append(decision_reason)

            if published_message_id is not None:
                updates.append("published_message_id = ?")
                params.append(published_message_id)

            if published_channel_id is not None:
                updates.append("published_channel_id = ?")
                params.append(published_channel_id)

            if published_thread_id is not None:
                updates.append("published_thread_id = ?")
                params.append(published_thread_id)

            params.append(app_id)
            query = f"UPDATE tp_applications SET {', '.join(updates)} WHERE id = ?"

            self.cursor.execute(query, params)

            # Если заявка одобрена, обновляем статистику
            if status == 'approved':
                # Получаем данные заявки
                self.cursor.execute('SELECT user_id, username, guild_id FROM tp_applications WHERE id = ?', (app_id,))
                app = self.cursor.fetchone()

                if app:
                    user_id = app['user_id']
                    username = app['username']
                    guild_id = app['guild_id']

                    # Обновляем статистику пользователя
                    self.cursor.execute('''
                        UPDATE user_stats 
                        SET applications_approved = applications_approved + 1
                        WHERE user_id = ? AND guild_id = ? AND stat_date = DATE('now')
                    ''', (user_id, guild_id))

                    # Обновляем общую статистику
                    self.update_server_stats(guild_id, {'approved_applications': 1})

                    # Обновляем статистику модератора
                    if moderator_id and moderator_name:
                        self.update_moderator_stats(moderator_id, moderator_name, guild_id,
                                                    {'applications_processed': 1})

            self.connection.commit()

            # Логируем изменение статуса
            if moderator_id and moderator_name:
                self.add_trade_log(
                    action=f'application_{status}',
                    application_id=app_id,
                    user_id=moderator_id,
                    username=moderator_name,
                    details=decision_reason or f"Статус изменен на {status}",
                    guild_id=0
                )

            return True

        except Exception as e:
            logger.error(f"❌ Ошибка обновления статуса заявки: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def get_pending_tp_applications(self, limit=50, guild_id=0):
        """Получение ожидающих заявок ТП"""
        try:
            self.cursor.execute('''
                SELECT * FROM tp_applications 
                WHERE status = 'pending' AND guild_id = ?
                ORDER BY created_at ASC
                LIMIT ?
            ''', (guild_id, limit))

            results = []
            for row in self.cursor.fetchall():
                app = dict(row)
                if app.get('image_urls'):
                    try:
                        app['image_urls'] = json.loads(app['image_urls'])
                    except:
                        app['image_urls'] = []
                else:
                    app['image_urls'] = []
                results.append(app)

            return results

        except Exception as e:
            logger.error(f"❌ Ошибка получения заявок: {e}")
            return []

    # ============ МЕТОДЫ ДЛЯ ПРЕДУПРЕЖДЕНИЙ ПРОФИЛЯ (/userwarn) ============

    def add_profile_warning(self, user_id, username, moderator_id, moderator_name,
                            violation_field, violation_details, warning_message,
                            warning_channel_id, time_limit_minutes, guild_id=0,
                            auto_action='none'):
        """Добавление предупреждения о нарушении профиля"""
        try:
            expires_at = datetime.now() + timedelta(minutes=time_limit_minutes)

            self.cursor.execute('''
                INSERT INTO profile_warnings 
                (user_id, username, moderator_id, moderator_name, violation_field,
                 violation_details, warning_message, warning_channel_id, 
                 time_limit_minutes, expires_at, auto_action, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, moderator_id, moderator_name, violation_field,
                  violation_details, warning_message, warning_channel_id,
                  time_limit_minutes, expires_at.strftime('%Y-%m-%d %H:%M:%S'),
                  auto_action, guild_id))

            warning_id = self.cursor.lastrowid

            # Обновляем счетчик предупреждений у пользователя
            self.cursor.execute('''
                UPDATE members 
                SET warnings_count = warnings_count + 1,
                    total_warns = total_warns + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND guild_id = ?
            ''', (user_id, guild_id))

            self.connection.commit()

            # Логируем действие
            self.add_moderation_log(
                moderator_id=moderator_id,
                moderator_name=moderator_name,
                action='profile_warning',
                target_id=user_id,
                target_name=username,
                reason=f"{violation_field}: {violation_details}",
                duration=f"{time_limit_minutes} минут",
                guild_id=guild_id
            )

            return warning_id

        except Exception as e:
            logger.error(f"❌ Ошибка добавления предупреждения профиля: {e}")
            if self.connection:
                self.connection.rollback()
            return None

    def update_profile_warning_message_ids(self, warning_id, warning_message_id=None,
                                           log_channel_id=None, log_message_id=None):
        """Обновление ID сообщений предупреждения"""
        try:
            updates = []
            params = []

            if warning_message_id is not None:
                updates.append("warning_message_id = ?")
                params.append(warning_message_id)

            if log_channel_id is not None:
                updates.append("log_channel_id = ?")
                params.append(log_channel_id)

            if log_message_id is not None:
                updates.append("log_message_id = ?")
                params.append(log_message_id)

            if updates:
                params.append(warning_id)
                query = f"UPDATE profile_warnings SET {', '.join(updates)} WHERE id = ?"
                self.cursor.execute(query, params)
                self.connection.commit()
                return True

            return False

        except Exception as e:
            logger.error(f"❌ Ошибка обновления ID сообщений: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def set_profile_warning_status(self, warning_id, status, user_notified=None,
                                   action_taken=False):
        """Установка статуса предупреждения профиля"""
        try:
            updates = ["status = ?"]
            params = [status]

            if user_notified is not None:
                updates.append("user_notified = ?")
                params.append(user_notified)

            if action_taken:
                updates.append("action_taken = ?")
                params.append(1)

            params.append(warning_id)
            query = f"UPDATE profile_warnings SET {', '.join(updates)} WHERE id = ?"

            self.cursor.execute(query, params)
            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка установки статуса предупреждения: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def add_profile_violation_history(self, warning_id, user_id, username,
                                      violation_field, old_value, new_value,
                                      action, moderator_action=None, points_added=0,
                                      guild_id=0):
        """Добавление записи в историю нарушений профиля"""
        try:
            self.cursor.execute('''
                INSERT INTO profile_violation_history 
                (warning_id, user_id, username, violation_field, old_value,
                 new_value, action, moderator_action, points_added, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (warning_id, user_id, username, violation_field, old_value,
                  new_value, action, moderator_action, points_added, guild_id))

            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка добавления истории нарушений: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def get_active_profile_warnings(self, user_id=None, guild_id=0):
        """Получение активных предупреждений профиля"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            if user_id:
                self.cursor.execute('''
                    SELECT * FROM profile_warnings 
                    WHERE user_id = ? 
                    AND guild_id = ?
                    AND status = 'pending'
                    AND expires_at > ?
                    ORDER BY created_at DESC
                ''', (user_id, guild_id, current_time))
            else:
                self.cursor.execute('''
                    SELECT * FROM profile_warnings 
                    WHERE guild_id = ?
                    AND status = 'pending'
                    AND expires_at > ?
                    ORDER BY created_at DESC
                ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения активных предупреждений: {e}")
            return []

    def get_expired_profile_warnings(self, guild_id=0):
        """Получение истекших предупреждений профиля"""
        try:
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            self.cursor.execute('''
                SELECT * FROM profile_warnings 
                WHERE guild_id = ?
                AND status = 'pending'
                AND expires_at <= ?
                ORDER BY expires_at ASC
            ''', (guild_id, current_time))

            return [dict(row) for row in self.cursor.fetchall()]
        except Exception as e:
            logger.error(f"❌ Ошибка получения истекших предупреждений: {e}")
            return []

    def get_profile_warning_by_id(self, warning_id):
        """Получение предупреждения профиля по ID"""
        try:
            self.cursor.execute('SELECT * FROM profile_warnings WHERE id = ?', (warning_id,))
            result = self.cursor.fetchone()
            return dict(result) if result else None
        except Exception as e:
            logger.error(f"❌ Ошибка получения предупреждения: {e}")
            return None

    # ============ МЕТОДЫ ДЛЯ ЛОГИРОВАНИЯ ============

    def add_moderation_log(self, moderator_id, moderator_name, action,
                           target_id, target_name, reason=None, duration=None,
                           channel_id=None, message_id=None, guild_id=0):
        """Добавление лога модерации"""
        try:
            self.cursor.execute('''
                INSERT INTO moderation_logs 
                (moderator_id, moderator_name, action, target_id, target_name,
                 reason, duration, channel_id, message_id, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (moderator_id, moderator_name, action, target_id, target_name,
                  reason, duration, channel_id, message_id, guild_id))

            self.connection.commit()
            return self.cursor.lastrowid

        except Exception as e:
            logger.error(f"❌ Ошибка добавления лога модерации: {e}")
            return None

    def add_action_log(self, user_id, username, action_type, action_details,
                       target_id=None, target_name=None, channel_id=None,
                       message_id=None, guild_id=0):
        """Добавление лога действий"""
        try:
            self.cursor.execute('''
                INSERT INTO action_logs 
                (user_id, username, action_type, action_details, target_id,
                 target_name, channel_id, message_id, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, action_type, action_details, target_id,
                  target_name, channel_id, message_id, guild_id))

            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка добавления лога действий: {e}")
            return False

    def add_trade_log(self, action, application_id=None, deal_id=None, user_id=None,
                      username=None, details=None, guild_id=0):
        """Добавление лога торговых операций"""
        try:
            self.cursor.execute('''
                INSERT INTO trade_logs 
                (application_id, deal_id, action, user_id, username, details, guild_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (application_id, deal_id, action, user_id, username, details, guild_id))

            self.connection.commit()
            return True

        except Exception as e:
            logger.error(f"❌ Ошибка добавления лога торговли: {e}")
            return False

    # ============ МЕТОДЫ ДЛЯ СТАТИСТИКИ ============

    def update_server_stats(self, guild_id, increments):
        """Обновление статистики сервера"""
        try:
            current_date = datetime.now().strftime('%Y-%m-%d')

            # Проверяем существование записи на сегодня
            self.cursor.execute('''
                SELECT * FROM server_stats 
                WHERE guild_id = ? AND stat_date = ?
            ''', (guild_id, current_date))

            if not self.cursor.fetchone():
                self.cursor.execute('''
                    INSERT INTO server_stats (guild_id, stat_date)
                    VALUES (?, ?)
                ''', (guild_id, current_date))

            # Собираем обновления
            updates = []
            params = []

            for field, increment in increments.items():
                updates.append(f"{field} = {field} + ?")
                params.append(increment)

            if updates:
                params.extend([guild_id, current_date])
                query = f'''
                    UPDATE server_stats 
                    SET {', '.join(updates)}
                    WHERE guild_id = ? AND stat_date = ?
                '''
                self.cursor.execute(query, params)
                self.connection.commit()

            return True

        except Exception as e:
            logger.error(f"❌ Ошибка обновления статистики: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    def get_statistics(self, guild_id=0):
        """Получение общей статистики сервера"""
        try:
            stats = {}

            # Участники
            stats['total_members'] = self.get_member_count(guild_id)
            stats['active_members'] = self.get_active_members_count(guild_id)

            # Заявки ТП
            self.cursor.execute('SELECT COUNT(*) as count FROM tp_applications WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_applications'] = result['count'] if result else 0

            self.cursor.execute(
                'SELECT COUNT(*) as count FROM tp_applications WHERE guild_id = ? AND status = "pending"', (guild_id,))
            result = self.cursor.fetchone()
            stats['pending_applications'] = result['count'] if result else 0

            self.cursor.execute(
                'SELECT COUNT(*) as count FROM tp_applications WHERE guild_id = ? AND status = "approved"', (guild_id,))
            result = self.cursor.fetchone()
            stats['approved_applications'] = result['count'] if result else 0

            # Предупреждения
            self.cursor.execute('SELECT COUNT(*) as count FROM warns WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_warns'] = result['count'] if result else 0

            # Муты
            self.cursor.execute('SELECT COUNT(*) as count FROM mutes WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_mutes'] = result['count'] if result else 0

            self.cursor.execute('SELECT COUNT(*) as count FROM voice_mutes WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_voice_mutes'] = result['count'] if result else 0

            # Баны
            self.cursor.execute('SELECT COUNT(*) as count FROM bans WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_bans'] = result['count'] if result else 0

            # Кики
            self.cursor.execute('SELECT COUNT(*) as count FROM kicks WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_kicks'] = result['count'] if result else 0

            # Все наказания
            self.cursor.execute('SELECT COUNT(*) as count FROM punishments WHERE guild_id = ?', (guild_id,))
            result = self.cursor.fetchone()
            stats['total_punishments'] = result['count'] if result else 0

            stats['last_updated'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            return stats

        except Exception as e:
            logger.error(f"❌ Ошибка получения статистики: {e}")
            return {}

    def update_moderator_stats(self, moderator_id, moderator_name, guild_id, increments):
        """Обновление статистики модератора"""
        try:
            current_date = datetime.now().strftime('%Y-%m-%d')

            # Проверяем существование записи на сегодня
            self.cursor.execute('''
                SELECT * FROM moderator_stats 
                WHERE moderator_id = ? AND guild_id = ? AND stat_date = ?
            ''', (moderator_id, guild_id, current_date))

            if not self.cursor.fetchone():
                self.cursor.execute('''
                    INSERT INTO moderator_stats 
                    (moderator_id, moderator_name, guild_id, stat_date)
                    VALUES (?, ?, ?, ?)
                ''', (moderator_id, moderator_name, guild_id, current_date))

            # Собираем обновления
            updates = []
            params = []

            for field, increment in increments.items():
                updates.append(f"{field} = {field} + ?")
                params.append(increment)

            if updates:
                params.extend([moderator_id, guild_id, current_date])
                query = f'''
                    UPDATE moderator_stats 
                    SET {', '.join(updates)}
                    WHERE moderator_id = ? AND guild_id = ? AND stat_date = ?
                '''
                self.cursor.execute(query, params)
                self.connection.commit()

            return True

        except Exception as e:
            logger.error(f"❌ Ошибка обновления статистики модератора: {e}")
            if self.connection:
                self.connection.rollback()
            return False

    # ============ УНИВЕРСАЛЬНЫЕ МЕТОДЫ ============

    def execute_query(self, query, params=None):
        """Выполнение произвольного запроса"""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)

            if query.strip().upper().startswith('SELECT'):
                return [dict(row) for row in self.cursor.fetchall()]
            else:
                self.connection.commit()
                return self.cursor.rowcount

        except Exception as e:
            logger.error(f"❌ Ошибка выполнения запроса: {e}")
            return None

    def close(self):
        """Закрытие соединения"""
        try:
            if self.connection:
                self.connection.close()
                logger.info("✅ Соединение с базой данных закрыто")
        except Exception as e:
            logger.error(f"❌ Ошибка закрытия соединения: {e}")

    def __del__(self):
        """Деструктор"""
        self.close()


# Создание экземпляра базы данных для использования
db = Database()