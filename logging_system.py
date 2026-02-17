import discord
from discord.ext import commands
from datetime import datetime
from config import *
import asyncio
import traceback


class ServerLogs(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.message_cache = {}  # Кэш сообщений для редактирования/удаления
        self.invite_cache = {}  # Кэш инвайтов

    async def log_to_channel(self, log_type, embed, guild):
        """Отправка лога в соответствующий канал"""
        try:
            channel_id = LOG_CHANNELS.get(log_type)
            if not channel_id:
                return False

            channel = guild.get_channel(channel_id)
            if not channel:
                print(f"❌ Канал для логов {log_type} не найден")
                return False

            await channel.send(embed=embed)
            return True

        except Exception as e:
            print(f"❌ Ошибка при отправке лога {log_type}: {e}")
            return False

    def get_moscow_time(self):
        """Получение московского времени"""
        return datetime.utcnow()

    # ============ ЛОГИ СООБЩЕНИЙ ============
    @commands.Cog.listener()
    async def on_message(self, message):
        """Логирование сообщений"""
        if message.author.bot or not message.guild:
            return

        # Кэшируем сообщение
        self.message_cache[message.id] = message

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        """Логирование удаления сообщений"""
        if message.author.bot or not message.guild:
            return

        embed = discord.Embed(
            title="🗑️ СООБЩЕНИЕ УДАЛЕНО",
            color=COLORS["WARNING"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Автор",
                        value=f"{message.author.mention}\n`{message.author}`",
                        inline=True)
        embed.add_field(name="📌 Канал", value=f"<#{message.channel.id}>", inline=True)

        if message.content:
            content = message.content[:500] + ("..." if len(message.content) > 500 else "")
            embed.add_field(name="📝 Содержание", value=f"```{content}```", inline=False)

        if message.attachments:
            attachments = "\n".join([f"[{a.filename}]({a.url})" for a in message.attachments[:3]])
            embed.add_field(name="📎 Вложения", value=attachments, inline=False)

        embed.set_footer(text=f"ID сообщения: {message.id}")

        await self.log_to_channel("MESSAGES", embed, message.guild)

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        """Логирование редактирования сообщений"""
        if before.author.bot or not before.guild or before.content == after.content:
            return

        embed = discord.Embed(
            title="✏️ СООБЩЕНИЕ ОТРЕДАКТИРОВАНО",
            color=COLORS["INFO"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Автор",
                        value=f"{before.author.mention}\n`{before.author}`",
                        inline=True)
        embed.add_field(name="📌 Канал", value=f"<#{before.channel.id}>", inline=True)

        old_content = before.content[:500] + ("..." if len(before.content) > 500 else "")
        new_content = after.content[:500] + ("..." if len(after.content) > 500 else "")

        embed.add_field(name="📝 Было", value=f"```{old_content}```", inline=False)
        embed.add_field(name="📝 Стало", value=f"```{new_content}```", inline=False)

        embed.set_footer(text=f"ID сообщения: {before.id}")

        await self.log_to_channel("MESSAGES", embed, before.guild)

    # ============ ЛОГИ РОЛЕЙ ============
    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Логирование изменений участника"""
        # Логирование изменения ролей
        if before.roles != after.roles:
            added_roles = [role for role in after.roles if role not in before.roles]
            removed_roles = [role for role in before.roles if role not in after.roles]

            if added_roles or removed_roles:
                embed = discord.Embed(
                    title="🎭 ИЗМЕНЕНИЕ РОЛЕЙ",
                    color=COLORS["INFO"],
                    timestamp=self.get_moscow_time()
                )

                embed.add_field(name="👤 Участник",
                                value=f"{after.mention}\n`{after}`",
                                inline=True)

                if added_roles:
                    roles_text = "\n".join([role.mention for role in added_roles[:5]])
                    embed.add_field(name="✅ Добавлены", value=roles_text, inline=True)

                if removed_roles:
                    roles_text = "\n".join([role.mention for role in removed_roles[:5]])
                    embed.add_field(name="❌ Удалены", value=roles_text, inline=True)

                embed.set_footer(text=f"ID: {after.id}")

                await self.log_to_channel("ROLES", embed, after.guild)

        # Логирование изменения ника
        if before.nick != after.nick:
            embed = discord.Embed(
                title="🏷️ ИЗМЕНЕНИЕ НИКА",
                color=COLORS["INFO"],
                timestamp=self.get_moscow_time()
            )

            embed.add_field(name="👤 Участник",
                            value=f"{after.mention}\n`{after}`",
                            inline=True)
            embed.add_field(name="🆔 ID", value=f"`{after.id}`", inline=True)

            if before.nick:
                embed.add_field(name="📝 Было", value=f"`{before.nick}`", inline=True)
            else:
                embed.add_field(name="📝 Было", value="Без ника", inline=True)

            if after.nick:
                embed.add_field(name="📝 Стало", value=f"`{after.nick}`", inline=True)
            else:
                embed.add_field(name="📝 Стало", value="Сброшен", inline=True)

            await self.log_to_channel("NICKNAMES", embed, after.guild)

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        """Логирование создания роли"""
        embed = discord.Embed(
            title="➕ СОЗДАНА НОВАЯ РОЛЬ",
            color=COLORS["SUCCESS"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="🎭 Роль", value=role.mention, inline=True)
        embed.add_field(name="🆔 ID", value=f"`{role.id}`", inline=True)
        embed.add_field(name="🎨 Цвет", value=f"`{str(role.color)}`", inline=True)
        embed.add_field(name="📊 Права", value=f"`{len([p for p, v in role.permissions if v])}` прав", inline=False)

        await self.log_to_channel("ROLES", embed, role.guild)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        """Логирование удаления роли"""
        embed = discord.Embed(
            title="➖ РОЛЬ УДАЛЕНА",
            color=COLORS["ERROR"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="🎭 Роль", value=f"`{role.name}`", inline=True)
        embed.add_field(name="🆔 ID", value=f"`{role.id}`", inline=True)
        embed.add_field(name="👥 Участников", value=f"`{len(role.members)}`", inline=True)

        await self.log_to_channel("ROLES", embed, role.guild)

    @commands.Cog.listener()
    async def on_guild_role_update(self, before, after):
        """Логирование обновления роли"""
        changes = []

        if before.name != after.name:
            changes.append(f"**Название:** `{before.name}` → `{after.name}`")

        if before.color != after.color:
            changes.append(f"**Цвет:** `{before.color}` → `{after.color}`")

        if before.permissions != after.permissions:
            changed_perms = []
            for perm, value in after.permissions:
                before_value = getattr(before.permissions, perm)
                if before_value != value:
                    changed_perms.append(f"`{perm}`: {'✅' if value else '❌'}")

            if changed_perms:
                changes.append(f"**Права:** {', '.join(changed_perms[:5])}")

        if changes:
            embed = discord.Embed(
                title="⚙️ РОЛЬ ОБНОВЛЕНА",
                color=COLORS["INFO"],
                timestamp=self.get_moscow_time()
            )

            embed.add_field(name="🎭 Роль", value=after.mention, inline=True)
            embed.add_field(name="🆔 ID", value=f"`{after.id}`", inline=True)
            embed.add_field(name="📝 Изменения", value="\n".join(changes), inline=False)

            await self.log_to_channel("ROLES", embed, after.guild)

    # ============ ЛОГИ ВХОДА/ВЫХОДА ============
    @commands.Cog.listener()
    async def on_member_join(self, member):
        """Логирование входа участника"""
        embed = discord.Embed(
            title="✅ УЧАСТНИК ПРИСОЕДИНИЛСЯ",
            description=f"Добро пожаловать на сервер, {member.mention}!",
            color=COLORS["SUCCESS"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Участник",
                        value=f"{member.mention}\n`{member}`",
                        inline=True)
        embed.add_field(name="🆔 ID", value=f"`{member.id}`", inline=True)
        embed.add_field(name="📅 Создан аккаунт",
                        value=f"<t:{int(member.created_at.timestamp())}:D>",
                        inline=True)
        embed.add_field(name="🎭 Ролей", value=f"`{len(member.roles) - 1}`", inline=True)

        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Участник #{member.guild.member_count}")

        await self.log_to_channel("JOINS_LEAVES", embed, member.guild)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        """Логирование выхода участника"""
        embed = discord.Embed(
            title="🚪 УЧАСТНИК ПОКИНУЛ СЕРВЕР",
            color=COLORS["WARNING"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Участник",
                        value=f"`{member}`",
                        inline=True)
        embed.add_field(name="🆔 ID", value=f"`{member.id}`", inline=True)
        embed.add_field(name="📅 Присоединился",
                        value=f"<t:{int(member.joined_at.timestamp())}:R>" if member.joined_at else "Неизвестно",
                        inline=True)
        embed.add_field(name="🎭 Ролей", value=f"`{len(member.roles) - 1}`", inline=True)

        roles = [role.mention for role in member.roles if not role.is_default()][:5]
        if roles:
            embed.add_field(name="📋 Роли", value=" ".join(roles), inline=False)

        embed.set_thumbnail(url=member.display_avatar.url)

        await self.log_to_channel("JOINS_LEAVES", embed, member.guild)

    # ============ ЛОГИ БАНОВ/КИКОВ ============
    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        """Логирование бана"""
        try:
            # Получаем информацию о бане
            ban = await guild.fetch_ban(user)
            reason = ban.reason or "Причина не указана"

            embed = discord.Embed(
                title="🔨 ПОЛЬЗОВАТЕЛЬ ЗАБАНЕН",
                color=COLORS["ERROR"],
                timestamp=self.get_moscow_time()
            )

            embed.add_field(name="👤 Пользователь",
                            value=f"`{user}`",
                            inline=True)
            embed.add_field(name="🆔 ID", value=f"`{user.id}`", inline=True)
            embed.add_field(name="📝 Причина", value=reason, inline=False)

            await self.log_to_channel("BANS_KICKS", embed, guild)

        except Exception as e:
            print(f"Ошибка при логировании бана: {e}")

    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        """Логирование разбана"""
        embed = discord.Embed(
            title="🔓 ПОЛЬЗОВАТЕЛЬ РАЗБАНЕН",
            color=COLORS["SUCCESS"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Пользователь",
                        value=f"`{user}`",
                        inline=True)
        embed.add_field(name="🆔 ID", value=f"`{user.id}`", inline=True)

        await self.log_to_channel("BANS_KICKS", embed, guild)

    # ============ ЛОГИ ГОЛОСОВЫХ КАНАЛОВ ============
    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Логирование голосовой активности"""
        # Вход в голосовой канал
        if not before.channel and after.channel:
            embed = discord.Embed(
                title="🎤 ВОШЕЛ В ГОЛОСОВОЙ КАНАЛ",
                color=COLORS["SUCCESS"],
                timestamp=self.get_moscow_time()
            )

            embed.add_field(name="👤 Участник",
                            value=f"{member.mention}\n`{member}`",
                            inline=True)
            embed.add_field(name="🔊 Канал", value=after.channel.mention, inline=True)

            await self.log_to_channel("VOICE", embed, member.guild)

        # Выход из голосового канала
        elif before.channel and not after.channel:
            embed = discord.Embed(
                title="🚪 ВЫШЕЛ ИЗ ГОЛОСОВОГО КАНАЛА",
                color=COLORS["WARNING"],
                timestamp=self.get_moscow_time()
            )

            embed.add_field(name="👤 Участник",
                            value=f"{member.mention}\n`{member}`",
                            inline=True)
            embed.add_field(name="🔊 Канал", value=before.channel.mention, inline=True)

            await self.log_to_channel("VOICE", embed, member.guild)

        # Переход между каналами
        elif before.channel and after.channel and before.channel != after.channel:
            embed = discord.Embed(
                title="🔄 ПЕРЕШЕЛ МЕЖДУ КАНАЛАМИ",
                color=COLORS["INFO"],
                timestamp=self.get_moscow_time()
            )

            embed.add_field(name="👤 Участник",
                            value=f"{member.mention}\n`{member}`",
                            inline=True)
            embed.add_field(name="🔊 Был в", value=before.channel.mention, inline=True)
            embed.add_field(name="🔊 Перешел в", value=after.channel.mention, inline=True)

            await self.log_to_channel("VOICE", embed, member.guild)

        # Включение/выключение микрофона/наушников
        elif before.channel and after.channel and before.channel == after.channel:
            changes = []

            if before.self_mute != after.self_mute:
                changes.append(f"**Микрофон:** {'🔇' if after.self_mute else '🎤'}")

            if before.self_deaf != after.self_deaf:
                changes.append(f"**Наушники:** {'🔇' if after.self_deaf else '🎧'}")

            if before.self_stream != after.self_stream:
                changes.append(f"**Стрим:** {'🎥' if after.self_stream else '❌'}")

            if before.self_video != after.self_video:
                changes.append(f"**Камера:** {'📹' if after.self_video else '❌'}")

            if changes:
                embed = discord.Embed(
                    title="⚙️ ИЗМЕНЕНИЕ НАСТРОЕК ГОЛОСА",
                    color=COLORS["INFO"],
                    timestamp=self.get_moscow_time()
                )

                embed.add_field(name="👤 Участник",
                                value=f"{member.mention}\n`{member}`",
                                inline=True)
                embed.add_field(name="🔊 Канал", value=after.channel.mention, inline=True)
                embed.add_field(name="📝 Изменения", value="\n".join(changes), inline=False)

                await self.log_to_channel("VOICE", embed, member.guild)

    # ============ ЛОГИ ИНВАЙТОВ ============
    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        """Логирование создания инвайта"""
        embed = discord.Embed(
            title="➕ СОЗДАН НОВЫЙ ИНВАЙТ",
            color=COLORS["SUCCESS"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="👤 Создатель",
                        value=f"{invite.inviter.mention}\n`{invite.inviter}`",
                        inline=True)
        embed.add_field(name="🔗 Код", value=f"`{invite.code}`", inline=True)
        embed.add_field(name="📌 Канал", value=invite.channel.mention, inline=True)

        if invite.max_uses:
            embed.add_field(name="👥 Макс. использований", value=f"`{invite.max_uses}`", inline=True)

        if invite.max_age:
            hours = invite.max_age // 3600
            embed.add_field(name="⏳ Время жизни", value=f"`{hours} часов`", inline=True)

        embed.add_field(name="📋 Использований", value=f"`{invite.uses}`", inline=True)

        await self.log_to_channel("INVITES", embed, invite.guild)

        # Сохраняем в кэш
        self.invite_cache[invite.code] = invite

    @commands.Cog.listener()
    async def on_invite_delete(self, invite):
        """Логирование удаления инвайта"""
        embed = discord.Embed(
            title="➖ ИНВАЙТ УДАЛЕН",
            color=COLORS["WARNING"],
            timestamp=self.get_moscow_time()
        )

        embed.add_field(name="🔗 Код", value=f"`{invite.code}`", inline=True)
        embed.add_field(name="📌 Канал", value=invite.channel.mention, inline=True)

        if invite.inviter:
            embed.add_field(name="👤 Создатель", value=f"`{invite.inviter}`", inline=True)

        embed.add_field(name="📋 Использований", value=f"`{invite.uses}`", inline=True)

        await self.log_to_channel("INVITES", embed, invite.guild)

        # Удаляем из кэша
        if invite.code in self.invite_cache:
            del self.invite_cache[invite.code]

    # ============ КОМАНДА ДЛЯ ПРОСМОТРА ЛОГОВ ============
    @commands.hybrid_command(
        name="logs",
        description="Информация о системе логирования"
    )
    @commands.has_any_role(*MODERATOR_ROLES, *ADMIN_ROLES)
    async def logs_info(self, ctx):
        """Информация о логах"""
        embed = discord.Embed(
            title="📊 СИСТЕМА ЛОГИРОВАНИЯ",
            description="Бот ведет логирование всех действий на сервере",
            color=COLORS["INFO"]
        )

        for log_type, channel_id in LOG_CHANNELS.items():
            channel = ctx.guild.get_channel(channel_id)
            if channel:
                embed.add_field(
                    name=f"📁 {log_type}",
                    value=f"Канал: {channel.mention}\nID: `{channel_id}`",
                    inline=True
                )
            else:
                embed.add_field(
                    name=f"❌ {log_type}",
                    value=f"Канал не найден\nID: `{channel_id}`",
                    inline=True
                )

        embed.add_field(
            name="📝 Что логируется",
            value="• Сообщения (удаление/редактирование)\n"
                  "• Роли (создание/удаление/изменение)\n"
                  "• Ники участников\n"
                  "• Вход/выход участников\n"
                  "• Баны/разбаны\n"
                  "• Голосовая активность\n"
                  "• Инвайты",
            inline=False
        )

        embed.set_footer(text=f"Всего типов логов: {len(LOG_CHANNELS)}")

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(ServerLogs(bot))