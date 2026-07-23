import os
import json
import discord
from discord.ext import commands

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

DATA_FILE = "data.json"

# --- 데이터 로드 및 저장 함수 ---
def load_data():
    if not os.path.exists(DATA_FILE):
        return {
            "users": {},
            "bank": {"bank_name": "미등록", "account_num": "미등록", "holder": "미등록"},
            "products": {
                "item_1": {"name": "게임아이템", "price": 10000, "stock": 5}
            },
            "settings": {
                "log_channel_id": None,
                "buyer_role_id": None,
                "tier_role_id": None
            }
        }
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
        label="입금자명",
        placeholder="입금하신 성함을 입력해주세요",
        required=True,
        max_length=20,
    )
    deposit_amount = discord.ui.TextInput(
        label="입금할 금액",
        placeholder="숫자만 입력해주세요 (예: 10000)",
        required=True,
        max_length=10,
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
            data["users"][user_id] = {"balance": 0, "total_charged": 0, "points": 0, "tier": "일반"}

        # 자동 충전 처리
        data["users"][user_id]["balance"] += amount
        data["users"][user_id]["total_charged"] += amount
        save_data(data)

        embed = discord.Embed(
            title="✅ 충전이 완료되었습니다",
            description=f"입금자명: **{name}**\n충전 금액: **{amount:,}원**\n\n현재 잔액: **{data['users'][user_id]['balance']:,}원**",
            color=discord.Color.green(),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# --- [셀렉트] 제품 구매 메뉴 ---
class BuySelect(discord.ui.Select):
    def __init__(self):
        data = load_data()
        options = []
        for key, item in data["products"].items():
            options.append(
                discord.SelectOption(
                    label=item["name"],
                    description=f"가격: {item['price']:,}원 | 남은 재고: {item['stock']}개",
                    value=key
                )
            )
        super().__init__(placeholder="구매할 상품을 선택해주세요.", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        data = load_data()
        user_id = str(interaction.user.id)
        item_key = self.values[0]
        item = data["products"][item_key]

        if user_id not in data["users"] or data["users"][user_id]["balance"] < item["price"]:
            await interaction.response.send_message("❌ 잔액이 부족합니다. 먼저 충전해주세요!", ephemeral=True)
            return

        if item["stock"] <= 0:
            await interaction.response.send_message("❌ 죄송합니다. 해당 상품은 품절되었습니다.", ephemeral=True)
            return

        # 구매 처리 (차감 및 재고 감소)
        data["users"][user_id]["balance"] -= item["price"]
        item["stock"] -= 1
        save_data(data)

        await interaction.response.send_message(f"🎉 **{item['name']}** 구매가 완료되었습니다!", ephemeral=True)

        # 로그 전송 및 역할 자동 지급 로직 (설정된 경우)
        settings = data["settings"]
        guild = interaction.guild

        if settings["log_channel_id"]:
            log_channel = guild.get_channel(settings["log_channel_id"])
            if log_channel:
                log_embed = discord.Embed(
                    title="🛒 제품 구매 로그",
                    description=f"구매자: {interaction.user.mention} (`{interaction.user.name}`)\n상품명: **{item['name']}**\n결제금액: **{item['price']:,}원**",
                    color=discord.Color.blue()
                )
                await log_channel.send(embed=log_embed)

        if settings["buyer_role_id"]:
            role = guild.get_role(settings["buyer_role_id"])
            if role:
                try:
                    await interaction.user.add_roles(role)
                except:
                    pass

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

# --- [뷰] 메인 자판기 버튼 4개 ---
class MainShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="제품", style=discord.ButtonStyle.blurple, custom_id="shop_product")
    async def product_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        embed = discord.Embed(title="🛒 제품 목록", description="구매 가능한 상품 목록입니다.", color=discord.Color.blurple())
        for key, item in data["products"].items():
            embed.add_field(name=f"🎮 {item['name']}", value=f"가격: {item['price']:,}원\n재고: {item['stock']}개", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="충전", style=discord.ButtonStyle.blurple, custom_id="shop_charge")
    async def charge_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        bank = data["bank"]
        embed = discord.Embed(
            title="💳 충전 수단 선택",
            description=f"원하시는 충전 수단을 선택해주세요.\n\n🏦 **계좌 안내**\n은행: `{bank['bank_name']}`\n계좌: `{bank['account_num']}`\n예금주: `{bank['holder']}`",
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, view=ChargeSelectView(), ephemeral=True)

    @discord.ui.button(label="정보", style=discord.ButtonStyle.blurple, custom_id="shop_info")
    async def info_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        user_id = str(interaction.user.id)
        user_info = data["users"].get(user_id, {"balance": 0, "total_charged": 0, "points": 0, "tier": "일반"})
        
        embed = discord.Embed(
            title="👤 내 정보",
            description=(
                f"• 닉네임: `{interaction.user.name}`\n"
                f"• 보유금액: `{user_info['balance']:,}원`\n"
                f"• 누적금액: `{user_info['total_charged']:,}원`\n"
                f"• 포인트 잔액: `{user_info['points']:,}원`\n"
                f"• 적용된 등급: `{user_info['tier']}`"
            ),
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="구매", style=discord.ButtonStyle.blurple, custom_id="shop_buy")
    async def buy_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("구매할 상품을 선택해주세요.", view=BuyView(), ephemeral=True)

# --- 관리자 명령어 ---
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

@bot.tree.command(name="계좌설정", description="상점에 표시될 계좌를 등록합니다.")
async def set_bank(interaction: discord.Interaction, 은행명: str, 계좌번호: str, 예금주: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("관리자만 사용할 수 있는 명령어입니다.", ephemeral=True)
        return

    data = load_data()
    data["bank"] = {"bank_name": 은행명, "account_num": 계좌번호, "holder": 예금주}
    save_data(data)
    await interaction.response.send_message(f"✅ 계좌가 등록되었습니다: {은행명} {계좌번호} ({예금주})", ephemeral=True)

@bot.tree.command(name="계좌", description="등록된 계좌를 확인합니다.")
async def get_bank(interaction: discord.Interaction):
    data = load_data()
    bank = data["bank"]
    await interaction.response.send_message(f"🏦 등록된 계좌: **{bank['bank_name']}** `{bank['account_num']}` (예금주: {bank['holder']})", ephemeral=True)

# 봇 실행 (토큰 입력)
bot.run("MTUyOTY5NDc1NTA2MjE1MzMwNw.G4y5aG.m50ZW4xTrPB6ZhRDSzzV3RAgm3op9JMUPJw0m8")

