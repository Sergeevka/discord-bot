import discord
from discord.ext import commands
from datetime import datetime
from config import *
from database import Database


class AdminCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = Database()

    @commands.hybrid_command(name="alist", description="Полная история наказаний пользователя")
    @commands.has_permissions(administrator=True)
    async def alist(self, ctx, пользователь: discord.Member = None, user_id: str = None):
        """Полная история всех наказаний пользователя"""

        # Определяем цель
        target = None
        target_id = None
        target_name = "Неизвестно"

        if пользователь:
            target = пользователь
            target_id = пользователь.id
            target_name = f"{пользователь.name}#{пользователь.discriminator}"
        elif user_id:
            try:
                target_id = int(user_id)
                target = ctx.guild.get_member(target_id)
                if target:
                    target_name = f"{target.name}#{target.discriminator}"
                else:
                    # Ищем в БД
                    member_data = self.db.get_member(target_id)
                    if member_data:
                        target_name = f"{member_data[1]}#{member_data[2]}" if member_data[2] else member_data[1]
            except ValueError:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="Неверный формат ID пользователя",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=True)
                return

        if not target_id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Укажите пользователя или его ID",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Получаем все данные из БД
        all_punishments = self.db.get_all_punishments(target_id)
        all_warns = self.db.get_all_warns(target_id)

        # Создаем ембед
        embed = discord.Embed(
            title=f"📋 ПОЛНАЯ ИСТОРИЯ: {target_name}",
            color=COLORS["INFO"],
            timestamp=datetime.utcnow()
        )

        if target and hasattr(target, 'avatar') and target.avatar:
            embed.set_thumbnail(url=target.avatar.url)

        embed.add_field(name="🆔 ID", value=f"`{target_id}`", inline=True)

        # Статистика
        total_punishments = len(all_punishments)
        active_punishments = len([p for p in all_punishments if p[10] == 1])
        total_warns = len(all_warns)
        active_warns = len([w for w in all_warns if w[6] == 1])

        embed.add_field(name="📊 Статистика",
                        value=f"""Всего наказаний: {total_punishments}
Активных: {active_punishments}
Всего варнов: {total_warns}
Активных варнов: {active_warns}""",
                        inline=True)

        # Группируем наказания по типам
        if all_punishments:
            types_summary = {}
            for punish in all_punishments:
                p_type = punish[4]  # punishment_type
                types_summary[p_type] = types_summary.get(p_type, 0) + 1

            summary_text = ""
            for p_type, count in types_summary.items():
                emoji = {
                    "voice_mute": "🔇",
                    "text_mute": "🔇",
                    "ban": "🔨",
                    "kick": "👢",
                    "warn": "⚠️"
                }.get(p_type, "❓")

                type_name = {
                    "voice_mute": "Войс мьют",
                    "text_mute": "Текст мьют",
                    "ban": "Бан",
                    "kick": "Кик",
                    "warn": "Варн"
                }.get(p_type, p_type)

                summary_text += f"{emoji} {type_name}: {count}\n"

            embed.add_field(name="📈 Типы наказаний", value=summary_text, inline=True)

        # Последние наказания
        if all_punishments:
            recent_text = ""
            for punish in all_punishments[:5]:
                p_id, user_id, username, mod_id, mod_name, p_type, reason, duration, expires_at, created_at, active, user_current_name, is_on_server = punish

                emoji = {
                    "voice_mute": "🔇",
                    "text_mute": "🔇",
                    "ban": "🔨",
                    "kick": "👢",
                    "warn": "⚠️"
                }.get(p_type, "❓")

                status = "🟢 Активно" if active == 1 else "🔴 Завершено"

                # Форматируем дату
                try:
                    created = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    time_str = f"<t:{int(created.timestamp())}:R>"
                except:
                    time_str = created_at

                recent_text += f"{emoji} **{p_type.upper()}** | {status}\n"
                recent_text += f"Причина: {reason[:50]}{'...' if len(reason) > 50 else ''}\n"
                recent_text += f"Модератор: {mod_name}\n"
                recent_text += f"Дата: {time_str}\n"

                if expires_at:
                    try:
                        expires = datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
                        recent_text += f"До: <t:{int(expires.timestamp())}:R>\n"
                    except:
                        recent_text += f"До: {expires_at}\n"

                recent_text += f"ID: #{p_id}\n\n"

            embed.add_field(name="📝 Последние наказания", value=recent_text, inline=False)

        # Варны
        if all_warns:
            warns_text = ""
            for warn in all_warns[:5]:
                w_id, user_id, username, mod_id, mod_name, reason, created_at, active = warn

                status = "🟢 Активно" if active == 1 else "🔴 Снят"

                try:
                    created = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    time_str = f"<t:{int(created.timestamp())}:R>"
                except:
                    time_str = created_at

                warns_text += f"⚠️ **Варн #{w_id}** | {status}\n"
                warns_text += f"Причина: {reason[:100]}{'...' if len(reason) > 100 else ''}\n"
                warns_text += f"Модератор: {mod_name}\n"
                warns_text += f"Дата: {time_str}\n\n"

            embed.add_field(name="⚠️ Последние варны", value=warns_text, inline=False)

        if not all_punishments and not all_warns:
            embed.add_field(name="✅", value="Нет записей о наказаниях", inline=False)

        embed.set_footer(text=f"Всего записей: {total_punishments + total_warns}")

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(AdminCommands(bot))