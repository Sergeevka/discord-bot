import discord
from discord.ext import commands
from discord.ui import Button, View
from config import *


class UserCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ============ ИНФОРМАЦИЯ О РОЛЯХ ============
    @commands.hybrid_command(name="roles", description="Показать информацию о ролях серверов")
    async def roles(self, ctx, server: str = None):
        embed = discord.Embed(
            title="🎮 СИСТЕМА РОЛЕЙ",
            color=COLORS["INFO"],
            description="Выберите сервер для получения роли"
        )

        if server and server in APPLICATION_ROLES:
            role_data = APPLICATION_ROLES[server]
            role = ctx.guild.get_role(role_data["role_id"])

            embed.add_field(name=f"Сервер {server} {role_data['emoji']}",
                            value=f"**Роль:** {role.mention if role else 'Не найдена'}\n"
                                  f"**Описание:** {role_data['description']}",
                            inline=False)
            embed.add_field(name="📝 Как получить?",
                            value="Используйте команды:\n"
                                  "`/mn [номер]` - с фото-доказательством\n",
                            inline=False)

        else:
            for server_id, data in APPLICATION_ROLES.items():
                role = ctx.guild.get_role(data["role_id"])
                embed.add_field(
                    name=f"Сервер {server_id} {data['emoji']}",
                    value=f"Роль: {role.mention if role else 'Не найдена'}\n{data['description']}",
                    inline=False
                )

            embed.set_footer(text="Используйте /roles [номер] для подробной информации")

        await ctx.send(embed=embed, ephemeral=True)

    # ============ ПОМОЩЬ ============
    @commands.hybrid_command(name="help", description="Показать список команд")
    async def help_command(self, ctx):
        embed = discord.Embed(
            title="📚 ПОМОЩЬ ПО КОМАНДАМ",
            color=COLORS["INFO"]
        )

        embed.add_field(
            name="🎮 Для всех",
            value="`/roles` - информация о ролях\n"
                  "`/roles [номер]` - подробно о роли\n"
                  "`/help` - эта справка",
            inline=False
        )

        embed.add_field(
            name="📋 Система заявок",
            value="`/mn [номер]` - заявка с фото\n",
            inline=False
        )

        # Только для модераторов
        if check_moderator(ctx) and check_channel(ctx):
            embed.add_field(
                name="🛡️ Для модераторов",
                value="`/vmute @user время причина`\n"
                      "`/unvmute @user причина`\n"
                      "`/ban @user время причина`\n"
                      "`/unban ID причина`\n"
                      "`/warn @user причина`\n"
                      "`/unwarn @user причина`\n"
                      "`/kick @user причина`",
                inline=False
            )

        embed.set_footer(text=f"Всего команд: {len(self.bot.commands)}")
        await ctx.send(embed=embed, ephemeral=True)

    # ============ ИНФОРМАЦИЯ О СЕРВЕРЕ ============
    @commands.hybrid_command(name="serverinfo", description="Информация о сервере")
    async def serverinfo(self, ctx):
        guild = ctx.guild

        embed = discord.Embed(
            title=f"📊 {guild.name}",
            color=COLORS["INFO"],
            timestamp=discord.utils.utcnow()
        )

        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        embed.add_field(name="👑 Владелец", value=guild.owner.mention, inline=True)
        embed.add_field(name="🆔 ID", value=f"`{guild.id}`", inline=True)
        embed.add_field(name="📅 Создан", value=f"<t:{int(guild.created_at.timestamp())}:D>", inline=True)

        embed.add_field(name="👥 Участники", value=f"`{guild.member_count}`", inline=True)
        embed.add_field(name="📌 Каналы", value=f"`{len(guild.channels)}`", inline=True)
        embed.add_field(name="🎭 Роли", value=f"`{len(guild.roles)}`", inline=True)

        embed.add_field(name="🌍 Регион", value=str(guild.preferred_locale).title(), inline=True)
        embed.add_field(name="📈 Уровень буста", value=f"`{guild.premium_tier}`", inline=True)
        embed.add_field(name="🚀 Бустеров", value=f"`{guild.premium_subscription_count}`", inline=True)

        if guild.banner:
            embed.set_image(url=guild.banner.url)

        await ctx.send(embed=embed)

    # ============ ИНФОРМАЦИЯ О ПОЛЬЗОВАТЕЛЕ ============
    @commands.hybrid_command(name="userinfo", description="Информация о пользователе")
    async def userinfo(self, ctx, member: discord.Member = None):
        member = member or ctx.author

        embed = discord.Embed(
            title=f"👤 {member.display_name}",
            color=member.color if member.color.value != 0 else COLORS["INFO"],
            timestamp=discord.utils.utcnow()
        )

        embed.set_thumbnail(url=member.display_avatar.url)

        embed.add_field(name="📛 Имя", value=f"`{member.name}#{member.discriminator}`", inline=True)
        embed.add_field(name="🆔 ID", value=f"`{member.id}`", inline=True)
        embed.add_field(name="🤖 Бот", value="✅" if member.bot else "❌", inline=True)

        embed.add_field(name="📅 Создан",
                        value=f"<t:{int(member.created_at.timestamp())}:D>\n"
                              f"(<t:{int(member.created_at.timestamp())}:R>)",
                        inline=True)

        if member.joined_at:
            embed.add_field(name="📅 На сервере",
                            value=f"<t:{int(member.joined_at.timestamp())}:D>\n"
                                  f"(<t:{int(member.joined_at.timestamp())}:R>)",
                            inline=True)

        # Роли
        roles = [role.mention for role in member.roles[1:][:10]]  # Без @everyone
        if roles:
            embed.add_field(name=f"🎭 Роли ({len(member.roles) - 1})",
                            value=" ".join(roles) + (
                                f"\n...и ещё {len(member.roles) - 11}" if len(member.roles) > 11 else ""),
                            inline=False)

        # Статус
        status_emoji = {
            "online": "🟢",
            "idle": "🟡",
            "dnd": "🔴",
            "offline": "⚫"
        }

        if member.status != discord.Status.offline:
            embed.add_field(name="📱 Статус", value=f"{status_emoji[str(member.status)]} {str(member.status).title()}",
                            inline=True)

        if member.activity:
            activity_type = str(member.activity.type).split('.')[-1].title()
            embed.add_field(name="🎮 Активность", value=f"{activity_type}: {member.activity.name}", inline=True)

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(UserCommands(bot))