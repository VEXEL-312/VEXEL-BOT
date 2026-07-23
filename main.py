
import os
import json
import discord
from discord.ext import commands

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

DATA_FILE = "shop_data.json"

# 데이터 구조 초기화 및 로드
def load_data():
    if not os.path.exists(DATA_FILE):
        default_data = {
            "bank_account": "등록된 계좌가 없습니다.",
            "log_channel_id": None,
            "buyer_role_id": None,
            "users": {},
            "products": {
                "게임아이템": {"price": 10000, "stock": 5}
            }
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=4)
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

@bot.event
async def on_ready():
    print(f"로그인 완료: {bot.user.name}")
    try:
        synced = await bot.tree.sync()
        print(f"슬래시 명령어 {len(synced)}개 동기화 완료")
    except Exception as e:
        print(e)

# --- [모달] 계좌이체 충전 입력 폼 ---
class DepositModal(discord.ui.Modal, title="계좌이체 충전"):
    depositor_name = discord.ui.TextInput(
        label="입금자명", placeholder="입금하신 성함을 입력해주세요", required=True, max_length=20
    )
    deposit_amount = discord.ui.TextInput(
        label="입금할 금액", placeholder="숫자만 입력해주세요 (예: 10000)", required=True, max_length=10
    )

    async def on_submit(self, interaction: discord.Interaction):
        name = self.depositor_name.value
        try:
            amount = int(self.deposit_amount.value)
        except ValueError:
            await interaction.response.send_message("❌ 금액은 숫자만 입력해주세요.", ephemeral=True)
            return

        data = load_data()
        user_id = str(interaction.user.id)
        if user_id not in data["users"]:
            data["users"][user_id] = {"balance": 0, "total_spent": 0, "points": 0, "tier": "일반"}

        data["users"][user_id]["balance"] += amount
        save_data(data)

        embed = discord.Embed(
            title="✅ 충전이 완료되었습니다",
            description=f"입금자명: **{name}**\n충전된 금액: **{amount:,}원**\n현재 잔액: **{data['users'][user_id]['balance']:,}원**",
            color=discord.Color.green(),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# --- [셀렉트 메뉴] 상품 구매 선택 ---
class BuySelect(discord.ui.Select):
    def __init__(self):
        data = load_data()
        options = []
        for prod_name, info in data["products"].items():
            options.append(discord.SelectOption(
                label=prod_name,
                description=f"가격: {info['price']:,}원 | 남은 재고: {info['stock']}개",
                value=prod_name
            ))
        if not options:
            options.append(discord.SelectOption(label="판매중인 상품 없음", value="none"))
        super().__init__(placeholder="구매할 상품을 선택해주세요.", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "none":
            await interaction.response.send_message("구매할 수 있는 상품이 없습니다.", ephemeral=True)
            return

        prod_name = self.values[0]
        data = load_data()
        prod_info = data["products"][prod_name]
        price = prod_info["price"]
        stock = prod_info["stock"]

        if stock <= 0:
            await interaction.response.send_message("❌ 해당 상품은 품절되었습니다.", ephemeral=True)
            return

        user_id = str(interaction.user.id)
        if user_id not in data["users"]:
            data["users"][user_id] = {"balance": 0, "total_spent": 0, "points": 0, "tier": "일반"}

        user_balance = data["users"][user_id]["balance"]
        if user_balance < price:
            await interaction.response.send_message(f"❌ 잔액이 부족합니다. (현재 잔액: {user_balance:,}원)", ephemeral=True)
            return

        # 구매 처리
        data["users"][user_id]["balance"] -= price
        data["users"][user_id]["total_spent"] += price
        data["products"][prod_name]["stock"] -= 1
        save_data(data)

        # 등급 자동 판정 (누적 금액 기준)
        total = data["users"][user_id]["total_spent"]
        tier = "일반"
        if total >= 50000:
            tier = "VIP"
        elif total >= 20000:
            tier = "우수"
        data["users"][user_id]["tier"] = tier
        save_data(data)

        await interaction.response.send_message(f"🎉 **{prod_name}** 구매가 완료되었습니다!", ephemeral=True)

        # 구매 로그 전송 및 역할 자동 지급
        guild = interaction.guild
        member = interaction.user

        # 역할 자동 지급 (설정되어 있다면)
        if data.get("buyer_role_id"):
            role = guild.get_role(data["buyer_role_id"])
            if role:
                try:
                    await member.add_roles(role)
                except:
                    pass

        # 로그 채널 전송
        if data.get("log_channel_id"):
            log_channel = guild.get_channel(data["log_channel_id"])
            if log_channel:
                log_embed = discord.Embed(
                    title="🛒 [구매 영수증]",
                    color=discord.Color.purple()
                )
                log_embed.add_field(name="구매자", value=f"{member.mention} (`{member.name}`)", inline=False)
                log_embed.add_field(name="상품명", value=prod_name, inline=True)
                log_embed.add_field(name="결제 금액", value=f"{price:,}원", inline=True)
                await log_channel.send(embed=log_embed)

class BuyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(BuySelect())

# --- [뷰] 충전 수단 선택 버튼 ---
class ChargeSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="계좌이체", style=discord.ButtonStyle.blurple, custom_id="bank_transfer")
    async def bank_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(DepositModal())

    @discord.ui.button(label="코인충전", style=discord.ButtonStyle.gray, custom_id="coin_charge")
    async def coin_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("코인 충전 기능은 준비 중입니다.", ephemeral=True)

# --- [뷰] 메인 자판기 버튼 4개 ---
class MainShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="제품", style=discord.ButtonStyle.blurple, custom_id="shop_product")
    async def product_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        embed = discord.Embed(title="🛒 제품 목록", description="구매 가능한 상품 목록입니다.", color=discord.Color.blurple())
        for prod_name, info in data["products"].items():
            embed.add_field(name=f"📦 {prod_name}", value=f"가격: {info['price']:,}원\n남은 재고: {info['stock']}개", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="충전", style=discord.ButtonStyle.blurple, custom_id="shop_charge")
    async def charge_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        embed = discord.Embed(
            title="💳 충전 수단 선택",
            description=f"원하시는 충전 수단을 선택해주세요.\n\n**계좌 안내:**\n{data['bank_account']}",
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, view=ChargeSelectView(), ephemeral=True)

    @discord.ui.button(label="정보", style=discord.ButtonStyle.blurple, custom_id="shop_info")
    async def info_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        user_id = str(interaction.user.id)
        user_info = data["users"].get(user_id, {"balance": 0, "total_spent": 0, "points": 0, "tier": "일반"})
        
        embed = discord.Embed(
            title="👤 내 정보",
            description=(
                f"• 닉네임: `{interaction.user.name}`\n"
                f"• 보유금액: `{user_info['balance']:,}원`\n"
                f"• 누적금액: `{user_info['total_spent']:,}원`\n"
                f"• 포인트 잔액: `{user_info['points']:,}원`\n"
                f"• 적용된 등급: `{user_info['tier']}`"
            ),
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="구매", style=discord.ButtonStyle.blurple, custom_id="shop_buy")
    async def buy_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("구매할 상품을 선택해주세요.", view=BuyView(), ephemeral=True)

# --- 관리자 명령어: 계좌 설정 ---
@bot.tree.command(name="계좌설정", description="상점에 등록될 계좌번호를 설정합니다.")
async def set_account(interaction: discord.Interaction, *, 계좌정보: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("관리자만 사용할 수 있는 명령어입니다.", ephemeral=True)
        return
    data = load_data()
    data["bank_account"] = 계좌정보
    save_data(data)
    await interaction.response.send_message(f"✅ 계좌 정보가 설정되었습니다:\n{계좌정보}", ephemeral=True)

# --- 명령어: 계좌 불러오기 ---
@bot.tree.command(name="계좌", description="상점 입금 계좌를 확인합니다.")
async def get_account(interaction: discord.Interaction):
    data = load_data()
    await interaction.response.send_message(f"💳 **입금 계좌 안내**\n{data['bank_account']}", ephemeral=True)

# --- 관리자 명령어: 로그채널 설정 ---
@bot.tree.command(name="로그설정", description="구매 로그가 전송될 채널을 설정합니다.")
async def set_log(interaction: discord.Interaction, 채널: discord.TextChannel):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("관리자만 사용할 수 있는 명령어입니다.", ephemeral=True)
        return
    data = load_data()
    data["log_channel_id"] = 채널.id
    save_data(data)
    await interaction.response.send_message(f"✅ 구매 로그 채널이 {채널.mention}(으)로 설정되었습니다.", ephemeral=True)

# --- 자판기 설치 명령어 ---
@bot.tree.command(name="자판기설치", description="메인 자판기 패널을 설치합니다.")
async def setup_shop(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("관리자만 사용할 수 있는 명령어입니다.", ephemeral=True)
        return

    embed = discord.Embed(
        title="VEXEL 상점",
        description="아래 버튼으로 이용해주세요\n수동 충전이나 문의는 관리자(개인 메시지)로 와주세요!",
        color=discord.Color.dark_theme(),
    )
    await interaction.channel.send(embed=embed, view=MainShopView())
    await interaction.response.send_message("자판기 패널이 설치되었습니다!", ephemeral=True)

bot.run("MTUyOTY5NDc1NTA2MjE1MzMwNw.G4y5aG.m50ZW4xTrPB6ZhRDSzzV3RAgm3op9JMUPJw0m8")

