import discord
from discord.ext import commands
from datetime import datetime, timedelta
from config import *
import traceback


class HistoryCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.history_pages = {}  # Словарь для хранения страниц истории по пользователю

    def get_moscow_time(self):
        """Получение текущего времени в МСК"""
        utc_time = datetime.utcnow()
        moscow_time = utc_time + timedelta(hours=3)
        return moscow_time

    def format_moscow_time(self, dt):
        """Форматирование времени в МСК"""
        moscow_dt = dt + timedelta(hours=3) if dt.tzinfo is None else dt
        return f"<t:{int(moscow_dt.timestamp())}:F> (<t:{int(moscow_dt.timestamp())}:R>)"

    def is_moderator(self, user):
        """Проверка, является ли пользователь модератором"""
        if not hasattr(user, 'roles'):
            return False
        user_roles = [role.id for role in user.roles]
        return any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles)

    def generate_history_pages(self, member, history, warns, guild_name, guild_id):
        """Генерация страниц истории наказаний"""
        pages = []
        punishments_per_page = 5

        if not history:
            # Если нет истории, создаем одну страницу
            embed = self.create_base_embed(member, guild_name, len(history), 0, 1, 1)
            embed.add_field(name="✅ История наказаний",
                            value="Пользователь не имеет истории наказаний", inline=False)
            pages.append(embed)
            return pages

        # Разделяем историю на страницы
        for i in range(0, len(history), punishments_per_page):
            page_num = len(pages) + 1
            total_pages = (len(history) + punishments_per_page - 1) // punishments_per_page

            embed = self.create_base_embed(member, guild_name, len(history),
                                           sum(1 for p in history if p['is_active']),
                                           page_num, total_pages)

            # Добавляем наказания для текущей страницы
            page_punishments = history[i:i + punishments_per_page]
            punishments_text = self.format_punishments(page_punishments, i)
            embed.add_field(name=f"📋 Наказания (стр. {page_num}/{total_pages})",
                            value=punishments_text, inline=False)

            # Добавляем предупреждения только на первой странице
            if page_num == 1 and warns:
                warns_text = self.format_warns(warns)
                embed.add_field(name="⚠️ Активные предупреждения", value=warns_text, inline=False)

            pages.append(embed)

        return pages

    def create_base_embed(self, member, guild_name, total_punishments, active_punishments, page_num, total_pages):
        """Создание базового эмбеда для страницы"""
        moscow_time = self.get_moscow_time()

        embed = discord.Embed(
            title=f"📜 ИСТОРИЯ НАКАЗАНИЙ",
            color=COLORS["INFO"],
            timestamp=moscow_time
        )

        # Основная информация о пользователе
        embed.set_author(name=f"{member.name}#{member.discriminator}",
                         icon_url=member.display_avatar.url)

        embed.add_field(name="👤 Пользователь",
                        value=f"{member.mention}\n`{member.name}#{member.discriminator}`",
                        inline=True)
        embed.add_field(name="🆔 ID", value=f"`{member.id}`", inline=True)
        embed.add_field(name="🏰 Сервер", value=guild_name, inline=True)

        # Статистика
        stats_text = f"📊 **Всего наказаний:** {total_punishments}\n"
        stats_text += f"🟢 **Активных:** {active_punishments}\n"
        stats_text += f"🔴 **Завершенных:** {total_punishments - active_punishments}"

        embed.add_field(name="📈 Статистика", value=stats_text, inline=True)

        # Номер страницы в футере
        embed.set_footer(text=f"Страница {page_num}/{total_pages} • ID: {member.id} • Время МСК")

        return embed

    def format_punishments(self, punishments, start_index):
        """Форматирование списка наказаний"""
        text = ""
        for idx, punish in enumerate(punishments, start=start_index + 1):
            p_type = punish['punishment_type']
            reason = punish['reason']
            active = punish['is_active']
            created_at = punish['created_at']
            expires_at = punish['expires_at']

            # Иконки для типов наказаний
            type_emoji = {
                "voice_mute": "🔇",
                "text_mute": "🔇",
                "ban": "🔨",
                "warn": "⚠️",
                "kick": "👢"
            }.get(p_type, "❓")

            status = "🟢 Активно" if active else "🔴 Завершено"
            p_type_display = p_type.replace('_', ' ').title()

            # Форматируем время
            try:
                created_dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                created_time = self.format_moscow_time(created_dt)
            except:
                created_time = created_at

            # Форматируем время истечения
            time_info = ""
            if expires_at:
                try:
                    expires_dt = datetime.strptime(expires_at, '%Y-%m-%d %H:%M:%S')
                    expires_time = self.format_moscow_time(expires_dt)
                    time_info = f"🔓 **Истекает:** {expires_time}"
                except:
                    time_info = f"🔓 **Истекает:** {expires_at}"
            else:
                time_info = "⏱️ **Срок:** Бессрочно"

            text += (
                f"**{type_emoji} #{punish['id']} | {p_type_display} | {status}**\n"
                f"📝 **Причина:** {reason[:100]}{'...' if len(reason) > 100 else ''}\n"
                f"📅 **Выдано:** {created_time}\n"
                f"{time_info}\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
            )

        return text if text else "Нет наказаний на этой странице"

    def format_warns(self, warns):
        """Форматирование списка предупреждений"""
        text = f"⚠️ **Активных варнов:** {len(warns)}/3\n"
        for i, warn in enumerate(warns[:3], 1):
            created_at = warn.get('created_at', 'Неизвестно')
            try:
                created_dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                created_time = self.format_moscow_time(created_dt)
            except:
                created_time = created_at

            text += f"**#{warn['id']}. {warn['reason'][:50]}{'...' if len(warn['reason']) > 50 else ''}**\n"
            text += f"📅 {created_time}\n━━━━━━\n"
        return text

    class HistoryView(discord.ui.View):
        """View для пагинации истории"""

        def __init__(self, pages, member_id, timeout=180):
            super().__init__(timeout=timeout)
            self.pages = pages
            self.current_page = 0
            self.member_id = member_id
            self.update_buttons()

        def update_buttons(self):
            """Обновление состояния кнопок"""
            self.first_page.disabled = self.current_page == 0
            self.prev_page.disabled = self.current_page == 0
            self.next_page.disabled = self.current_page == len(self.pages) - 1
            self.last_page.disabled = self.current_page == len(self.pages) - 1
            self.page_counter.label = f"Страница {self.current_page + 1}/{len(self.pages)}"

        def create_embed(self):
            """Создание эмбеда для текущей страницы"""
            return self.pages[self.current_page]

        @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary, disabled=True)
        async def first_page(self, interaction: discord.Interaction, button: discord.ui.Button):
            await interaction.response.defer()
            self.current_page = 0
            self.update_buttons()
            await interaction.message.edit(embed=self.create_embed(), view=self)

        @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.primary, disabled=True)
        async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
            await interaction.response.defer()
            self.current_page -= 1
            self.update_buttons()
            await interaction.message.edit(embed=self.create_embed(), view=self)

        @discord.ui.button(emoji="🔢", style=discord.ButtonStyle.secondary, disabled=True)
        async def page_counter(self, interaction: discord.Interaction, button: discord.ui.Button):
            pass  # Это просто счетчик, не нужно обрабатывать

        @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.primary)
        async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
            await interaction.response.defer()
            self.current_page += 1
            self.update_buttons()
            await interaction.message.edit(embed=self.create_embed(), view=self)

        @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary)
        async def last_page(self, interaction: discord.Interaction, button: discord.ui.Button):
            await interaction.response.defer()
            self.current_page = len(self.pages) - 1
            self.update_buttons()
            await interaction.message.edit(embed=self.create_embed(), view=self)

        @discord.ui.button(emoji="❌", style=discord.ButtonStyle.danger)
        async def close_history(self, interaction: discord.Interaction, button: discord.ui.Button):
            await interaction.response.defer()
            await interaction.message.delete()

    @commands.hybrid_command(name="history", description="Полная история наказаний пользователя")
    @discord.app_commands.describe(member="Пользователь для просмотра истории")
    async def history(self, ctx, member: discord.Member = None):
        """Полная история наказаний пользователя с пагинацией"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Если member не указан, показываем историю автора команды
        if not member:
            member = ctx.author

        try:
            # Получаем историю наказаний из базы данных
            history = self.db.get_punishment_history(member.id, guild_id=ctx.guild.id)

            # Получаем информацию о варнах
            warns = self.db.get_active_warns(member.id, ctx.guild.id)

            # Сортируем историю по дате (новые сначала)
            if history:
                history_sorted = sorted(history, key=lambda x: x['created_at'], reverse=True)
            else:
                history_sorted = []

            # Генерируем страницы
            pages = self.generate_history_pages(member, history_sorted, warns,
                                                ctx.guild.name, ctx.guild.id)

            # Создаем View с пагинацией
            view = self.HistoryView(pages, member.id)

            # Отправляем первую страницу
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=pages[0], view=view)
            else:
                await ctx.send(embed=pages[0], view=view)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()

    @commands.hybrid_command(name="punishmentinfo", description="Подробная информация о наказании")
    @discord.app_commands.describe(punishment_id="ID наказания")
    async def punishmentinfo(self, ctx, punishment_id: int):
        """Подробная информация о наказании по ID"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Получаем информацию о наказании
            punishment_info = self.db.execute_query(
                "SELECT * FROM punishments WHERE id = ? AND guild_id = ?",
                (punishment_id, ctx.guild.id)
            )

            if not punishment_info:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description=f"Наказание `#{punishment_id}` не найдено",
                    color=COLORS["ERROR"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, ephemeral=True)
                return

            punish = punishment_info[0]
            moscow_time = self.get_moscow_time()

            # Получаем пользователя
            user_id = punish['user_id']
            member = ctx.guild.get_member(user_id)
            username = punish['username']

            # Иконка типа наказания
            type_emoji = {
                "voice_mute": "🔇",
                "text_mute": "🔇",
                "ban": "🔨",
                "warn": "⚠️",
                "kick": "👢"
            }.get(punish['punishment_type'], "❓")

            embed = discord.Embed(
                title=f"{type_emoji} ИНФОРМАЦИЯ О НАКАЗАНИИ #{punishment_id}",
                color=COLORS["INFO"],
                timestamp=moscow_time
            )

            # Пользователь
            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention if member else 'Не на сервере'}\n"
                                  f"Имя: {username}\n"
                                  f"ID: `{user_id}`",
                            inline=False)

            # Модератор
            embed.add_field(name="🛡️ Модератор",
                            value=f"Имя: {punish['moderator_name']}\n"
                                  f"ID: `{punish['moderator_id']}`",
                            inline=True)

            # Тип и статус
            p_type_display = punish['punishment_type'].replace('_', ' ').title()
            status = "🟢 Активно" if punish['is_active'] else "🔴 Завершено"
            embed.add_field(name="📊 Тип и статус",
                            value=f"Тип: {p_type_display}\n"
                                  f"Статус: {status}",
                            inline=True)

            # Причина
            embed.add_field(name="📝 Причина",
                            value=punish['reason'],
                            inline=False)

            # Время выдачи
            try:
                created_at = datetime.strptime(punish['created_at'], '%Y-%m-%d %H:%M:%S')
                created_time = self.format_moscow_time(created_at)
            except:
                created_time = punish['created_at']

            embed.add_field(name="⏱️ Время выдачи",
                            value=created_time,
                            inline=True)

            # Время истечения
            if punish['expires_at']:
                try:
                    expires_at = datetime.strptime(punish['expires_at'], '%Y-%m-%d %H:%M:%S')
                    expires_time = self.format_moscow_time(expires_at)
                except:
                    expires_time = punish['expires_at']

                embed.add_field(name="📅 Истекает",
                                value=expires_time,
                                inline=True)

            # Длительность
            if punish['duration_seconds']:
                duration = punish['duration_seconds']
                if duration >= 86400:
                    duration_text = f"{duration // 86400} дней"
                elif duration >= 3600:
                    duration_text = f"{duration // 3600} часов"
                elif duration >= 60:
                    duration_text = f"{duration // 60} минут"
                else:
                    duration_text = f"{duration} секунд"

                embed.add_field(name="⏳ Длительность",
                                value=duration_text,
                                inline=True)

            embed.set_footer(text="Время МСК")

            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()

    @commands.hybrid_command(name="searchpunishments", description="Поиск наказаний по имени пользователя")
    @discord.app_commands.describe(search_query="Имя или часть имени пользователя")
    async def searchpunishments(self, ctx, search_query: str):
        """Поиск наказаний по имени пользователя"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Ищем участников
            members = self.db.search_members(search_query, guild_id=ctx.guild.id)

            if not members:
                embed = discord.Embed(
                    title="🔍 РЕЗУЛЬТАТЫ ПОИСКА",
                    description=f"Пользователи по запросу `{search_query}` не найдены",
                    color=COLORS["INFO"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, ephemeral=True)
                return

            moscow_time = self.get_moscow_time()

            embed = discord.Embed(
                title=f"🔍 РЕЗУЛЬТАТЫ ПОИСКА: `{search_query}`",
                description=f"Найдено пользователей: {len(members)}",
                color=COLORS["INFO"],
                timestamp=moscow_time
            )

            for i, member_data in enumerate(members[:5], 1):
                user_id = member_data['user_id']
                username = member_data['username']
                display_name = member_data['display_name'] or username
                warnings_count = member_data['warnings_count']

                # Получаем историю наказаний пользователя
                history = self.db.get_punishment_history(user_id, guild_id=ctx.guild.id)
                total_punishments = len(history)
                active_punishments = sum(1 for p in history if p['is_active'])

                # Ищем участника на сервере
                member = ctx.guild.get_member(user_id)

                embed.add_field(
                    name=f"👤 {i}. {display_name}",
                    value=f"**ID:** `{user_id}`\n"
                          f"**На сервере:** {'✅' if member else '❌'}\n"
                          f"**Всего наказаний:** {total_punishments}\n"
                          f"**Активных:** {active_punishments}\n"
                          f"**Варнов:** {warnings_count}/3\n"
                          f"[Просмотреть историю](/history <@{user_id}>)",
                    inline=False
                )

            if len(members) > 5:
                embed.add_field(
                    name="ℹ️ Информация",
                    value=f"Показано 5 из {len(members)} найденных пользователей",
                    inline=False
                )

            embed.set_footer(text="Время МСК")

            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()

    @commands.hybrid_command(name="topoffenders", description="Топ нарушителей сервера")
    @discord.app_commands.describe(limit="Количество нарушителей (по умолчанию 10)")
    async def topoffenders(self, ctx, limit: int = 10):
        """Топ нарушителей сервера"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Получаем топ нарушителей
            offenders = self.db.get_top_offenders(limit, ctx.guild.id)

            if not offenders:
                embed = discord.Embed(
                    title="🏆 ТОП НАРУШИТЕЛЕЙ",
                    description="На сервере пока нет нарушителей",
                    color=COLORS["INFO"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed)
                else:
                    await ctx.send(embed=embed)
                return

            moscow_time = self.get_moscow_time()

            embed = discord.Embed(
                title=f"🏆 ТОП {limit} НАРУШИТЕЛЕЙ СЕРВЕРА",
                description=f"Самые проблемные пользователи сервера {ctx.guild.name}",
                color=COLORS["WARNING"],
                timestamp=moscow_time
            )

            for i, offender in enumerate(offenders, 1):
                user_id = offender['user_id']
                username = offender['username']
                punishments = offender['punishments']
                warns = offender['warns']

                # Ищем участника на сервере
                member = ctx.guild.get_member(user_id)
                mention = member.mention if member else f"`{username}`"

                # Медальки для топ-3
                medal = ""
                if i == 1:
                    medal = "🥇"
                elif i == 2:
                    medal = "🥈"
                elif i == 3:
                    medal = "🥉"
                else:
                    medal = f"**{i}.**"

                embed.add_field(
                    name=f"{medal} {username}",
                    value=f"**Упоминание:** {mention}\n"
                          f"**Наказания:** {punishments}\n"
                          f"**Варны:** {warns}\n"
                          f"**ID:** `{user_id}`",
                    inline=False
                )

            # Статистика сервера
            stats = self.db.get_statistics(ctx.guild.id)

            embed.add_field(
                name="📊 СТАТИСТИКА СЕРВЕРА",
                value=f"**Всего участников:** {stats.get('total_members', 0)}\n"
                      f"**Всего наказаний:** {stats.get('total_punishments', 0)}\n"
                      f"**Активных наказаний:** {stats.get('active_punishments', 0)}\n"
                      f"**Всего варнов:** {stats.get('total_warns', 0)}",
                inline=False
            )

            embed.set_footer(text=f"Сервер: {ctx.guild.name} • Время МСК")

            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()


async def setup(bot):
    await bot.add_cog(HistoryCommands(bot))