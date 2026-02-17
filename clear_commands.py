import discord
from discord.ext import commands
from datetime import datetime
from config import *
from database import Database


class ClearCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = Database()

    def is_moderator(self, user):
        """Проверка, является ли пользователь модератором"""
        user_roles = [role.id for role in user.roles]
        return any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles)

    @commands.hybrid_command(name="clear", description="Очистить сообщения в канале")
    async def clear(self, ctx, amount: int = 10, channel: discord.TextChannel = None):
        """
        Очистить сообщения в канале
        amount: количество сообщений для удаления (1-100, -1 для удаления всех)
        channel: канал для очистки (по умолчанию текущий)
        """
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Определяем канал для очистки
        target_channel = channel or ctx.channel

        # Проверяем права бота
        if not target_channel.permissions_for(ctx.guild.me).manage_messages:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота нет прав на управление сообщениями в этом канале",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Если amount = -1, удаляем все сообщения
            if amount == -1:
                limit = 1000
                message_text = "все сообщения"
            else:
                if amount < 1 or amount > 100:
                    embed = discord.Embed(
                        title="❌ ОШИБКА",
                        description="Можно удалить от 1 до 100 сообщений (или -1 для удаления всех)",
                        color=COLORS["ERROR"]
                    )
                    await ctx.send(embed=embed, ephemeral=True)
                    return
                limit = amount + 1  # +1 для команды
                message_text = f"{amount} сообщений"

            # Удаляем сообщения
            deleted = await target_channel.purge(limit=limit)
            deleted_count = len(deleted) - 1 if amount != -1 else len(deleted)

            # Отправляем сообщение об успехе
            embed = discord.Embed(
                title="🧹 ОЧИСТКА СООБЩЕНИЙ",
                description=f"Успешно очищено **{deleted_count}** сообщений",
                color=COLORS["SUCCESS"],
                timestamp=datetime.utcnow()
            )
            embed.add_field(name="📁 Канал", value=target_channel.mention, inline=True)
            embed.add_field(name="🗑️ Удалено", value=f"{deleted_count}", inline=True)
            embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)

            message = await ctx.send(embed=embed)
            await asyncio.sleep(5)
            await message.delete()

        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота нет прав для удаления сообщений",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Ошибка: {e}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(ClearCommands(bot))