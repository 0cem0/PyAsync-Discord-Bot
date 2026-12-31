import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands, tasks

NOMS_ROLES_MEMBRES = {"membre", "membres", "member", "members", "vérifié", "verifie", "verified"}
INTERVALLE_HEURES = 6
FICHIER_ETAT = Path(__file__).with_name("etat.json")

CRITIQUE, ELEVE, MOYEN, FAIBLE = range(4)
NIVEAUX = {
    CRITIQUE: "🔴 Critique",
    ELEVE: "🟠 Élevé",
    MOYEN: "🟡 Moyen",
    FAIBLE: "🔵 Faible",
}

PERMS_GRAVES = {
    "administrator": "Administrateur",
    "manage_guild": "Gérer le serveur",
    "manage_roles": "Gérer les rôles",
    "manage_channels": "Gérer les salons",
    "manage_webhooks": "Gérer les webhooks",
    "ban_members": "Bannir des membres",
    "kick_members": "Expulser des membres",
    "moderate_members": "Exclure temporairement",
    "manage_messages": "Gérer les messages",
    "manage_threads": "Gérer les fils",
    "manage_nicknames": "Gérer les pseudos",
}
PERMS_SPAM = {
    "mention_everyone": "Mentionner @everyone, @here et tous les rôles",
    "use_external_apps": "Utiliser des applications externes",
    "bypass_slowmode": "Contourner le mode lent",
    "send_tts_messages": "Envoyer des messages TTS",
    "send_polls": "Créer des sondages",
    "create_public_threads": "Créer des fils publics",
    "create_private_threads": "Créer des fils privés",
    "create_instant_invite": "Créer des invitations",
}
SPAM_IMPORTANT = {"mention_everyone", "use_external_apps", "bypass_slowmode"}


@dataclass(frozen=True)
class Faille:
    niveau: int
    titre: str
    detail: str
    correction: str

    @property
    def cle(self) -> str:
        return hashlib.sha256(f"{self.titre}|{self.detail}".encode()).hexdigest()[:16]


def liste(elements, maximum=10) -> str:
    elements = sorted(elements)
    texte = ", ".join(elements[:maximum])
    if len(elements) > maximum:
        texte += f" et {len(elements) - maximum} autre(s)"
    return texte


def roles_publics(guild: discord.Guild) -> list:
    return [guild.default_role] + [
        r for r in guild.roles
        if not r.is_default() and not r.managed and r.name.strip().lower() in NOMS_ROLES_MEMBRES
    ]


def droits_serveur(role: discord.Role) -> discord.Permissions:
    return discord.Permissions(role.permissions.value | role.guild.default_role.permissions.value)


def verifier_reglages(guild: discord.Guild) -> list:
    failles = []
    chemin = "Paramètres du serveur > Configuration de la sécurité"

    if guild.verification_level <= discord.VerificationLevel.low:
        aucun = guild.verification_level == discord.VerificationLevel.none
        failles.append(Faille(
            ELEVE if aucun else MOYEN,
            "Niveau de vérification trop bas",
            "Des comptes fraîchement créés peuvent écrire immédiatement.",
            f"{chemin} > Niveau de vérification : au moins « Moyen » (compte de plus de 5 minutes).",
        ))
    if guild.mfa_level == discord.MFALevel.disabled:
        failles.append(Faille(
            MOYEN,
            "Double authentification non exigée pour la modération",
            "Un compte modérateur volé suffit pour détruire le serveur.",
            f"{chemin} : exiger la 2FA pour les actions de modération (réservé au propriétaire).",
        ))
    if guild.explicit_content_filter != discord.ContentFilter.all_members:
        failles.append(Faille(
            FAIBLE,
            "Filtre des images explicites incomplet",
            "Un raid peut poster des images choquantes.",
            f"{chemin} : filtrer les médias de tous les membres.",
        ))
    if guild.default_notifications == discord.NotificationLevel.all_messages:
        failles.append(Faille(
            FAIBLE,
            "Notifications par défaut sur « Tous les messages »",
            "Pendant un spam, chaque message notifie tout le monde.",
            "Paramètres du serveur > Engagement : choisir « Seulement les @mentions ».",
        ))
    if "COMMUNITY" in guild.features and guild.safety_alerts_channel is None:
        failles.append(Faille(
            MOYEN,
            "Aucun salon d'alertes de sécurité",
            "Les alertes de raid de Discord ne sont envoyées nulle part.",
            f"{chemin} : activer les alertes d'activité et choisir un salon réservé au staff.",
        ))
    if guild.is_raid_detected():
        failles.append(Faille(
            CRITIQUE,
            "Raid détecté par Discord",
            "Discord signale une activité de raid sur le serveur.",
            "Mettre en pause les invitations et les MP depuis Sécurité, puis vérifier les derniers arrivants.",
        ))
    return failles


def verifier_roles(guild: discord.Guild) -> list:
    failles = []
    publics = roles_publics(guild)

    for role in publics:
        droits = droits_serveur(role)
        if not role.is_default():
            droits = discord.Permissions(droits.value & ~guild.default_role.permissions.value)
        nom = "@everyone" if role.is_default() else role.name
        ou = f"Paramètres du serveur > Rôles > {nom} > Permissions"

        graves = [fr for p, fr in PERMS_GRAVES.items() if getattr(droits, p)]
        if graves:
            failles.append(Faille(
                CRITIQUE,
                f"{nom} a des permissions de modération",
                f"N'importe quel membre peut : {liste(graves, 15)}.",
                f"{ou} : désactiver ces permissions.",
            ))
        if droits.administrator:
            continue

        forts = [fr for p, fr in PERMS_SPAM.items() if p in SPAM_IMPORTANT and getattr(droits, p)]
        if forts:
            failles.append(Faille(
                ELEVE,
                f"{nom} peut spammer massivement",
                f"Activé : {liste(forts)}.",
                f"{ou} : désactiver ces permissions.",
            ))
        autres = [fr for p, fr in PERMS_SPAM.items() if p not in SPAM_IMPORTANT and getattr(droits, p)]
        if autres:
            failles.append(Faille(
                FAIBLE,
                f"{nom} : permissions à limiter",
                f"Utilisables pour du spam : {liste(autres)}.",
                f"{ou} : désactiver celles dont les membres n'ont pas besoin.",
            ))

    admins = [r.name for r in guild.roles if r.permissions.administrator and not r.managed]
    if len(admins) > 2:
        failles.append(Faille(
            MOYEN,
            f"{len(admins)} rôles ont Administrateur",
            liste(admins),
            "Garder Administrateur sur 1 ou 2 rôles et donner aux autres seulement ce qu'il leur faut.",
        ))
    bots_admin = [r.name for r in guild.roles if r.permissions.administrator and r.is_bot_managed()]
    if bots_admin:
        failles.append(Faille(
            ELEVE,
            "Des bots sont Administrateur",
            f"Si l'un d'eux est piraté, tout le serveur tombe : {liste(bots_admin)}.",
            "Retirer Administrateur à ces bots et leur donner uniquement les permissions utiles.",
        ))
    mentionnables = [r.name for r in guild.roles if r.mentionable and not r.is_default()]
    if mentionnables:
        failles.append(Faille(
            FAIBLE,
            "Rôles mentionnables par tous",
            liste(mentionnables),
            "Dans chaque rôle > Affichage : désactiver « Autoriser tout le monde à @mentionner ce rôle ».",
        ))
    return failles


def verifier_salons(guild: discord.Guild) -> list:
    failles = []
    sensibles = {
        "administrator", "manage_roles", "manage_channels", "manage_webhooks",
        "manage_messages", "manage_threads", "mention_everyone",
        "use_external_apps", "bypass_slowmode",
    }
    noms = {**PERMS_GRAVES, **PERMS_SPAM, "manage_roles": "Gérer les permissions"}
    sans_mode_lent = set()

    for role in roles_publics(guild):
        base = droits_serveur(role)
        if base.administrator:
            continue
        nom = "@everyone" if role.is_default() else role.name
        trouves = {}
        for salon in guild.channels:
            if isinstance(salon, discord.CategoryChannel):
                continue
            droits = salon.permissions_for(role)
            for p in sensibles:
                deja_signale = (not role.is_default()
                                and getattr(salon.permissions_for(guild.default_role), p))
                if getattr(droits, p) and not getattr(base, p) and not deja_signale:
                    trouves.setdefault(p, set()).add(salon.name)
            if (isinstance(salon, discord.TextChannel) and droits.view_channel
                    and droits.send_messages and salon.slowmode_delay == 0):
                sans_mode_lent.add(salon.name)

        for p, salons in sorted(trouves.items()):
            failles.append(Faille(
                CRITIQUE if p in PERMS_GRAVES or p == "manage_roles" else ELEVE,
                f"{nom} : « {noms[p]} » autorisé dans certains salons",
                f"Salons : {liste(salons)}.",
                f"Modifier le salon > Permissions > {nom} : passer « {noms[p]} » sur ❌.",
            ))

    if sans_mode_lent:
        failles.append(Faille(
            FAIBLE,
            "Salons publics sans mode lent",
            liste(sans_mode_lent),
            "Modifier le salon > Vue d'ensemble > Mode lent : 5 à 10 secondes.",
        ))
    return failles


async def verifier_automod(guild: discord.Guild) -> list:
    chemin = "Paramètres du serveur > AutoMod"
    types = discord.AutoModRuleTriggerType
    actives = [r for r in await guild.fetch_automod_rules() if r.enabled]
    bloquantes = {
        r.trigger.type for r in actives
        if any(a.type != discord.AutoModRuleActionType.send_alert_message for a in r.actions)
    }
    failles = []
    if types.mention_spam not in bloquantes:
        failles.append(Faille(
            ELEVE,
            "Aucun blocage du spam de mentions",
            "Un raideur peut mentionner des dizaines de personnes par message.",
            f"{chemin} : activer « Bloquer le spam de mentions » avec blocage du message.",
        ))
    if types.spam not in bloquantes:
        failles.append(Faille(
            MOYEN,
            "Aucun filtre anti-spam",
            "Le spam de contenu répété ou suspect n'est pas bloqué.",
            f"{chemin} : activer « Bloquer le contenu suspecté de spam ».",
        ))
    if not bloquantes & {types.keyword, types.keyword_preset, types.harmful_link}:
        failles.append(Faille(
            FAIBLE,
            "Aucun filtre de mots ou de liens",
            "Les invitations vers d'autres serveurs et les insultes passent.",
            f"{chemin} : créer une règle de mots, par exemple avec *discord.gg/*.",
        ))
    return failles


async def verifier_webhooks(guild: discord.Guild) -> list:
    webhooks = [w for w in await guild.webhooks() if w.type == discord.WebhookType.incoming]
    if not webhooks:
        return []
    return [Faille(
        FAIBLE,
        f"{len(webhooks)} webhook(s) actif(s)",
        liste(f"{w.name} (#{w.channel.name if w.channel else '?'})" for w in webhooks),
        "Paramètres du serveur > Intégrations > Webhooks : supprimer ceux que tu ne reconnais pas. "
        "Une URL de webhook divulguée permet de spammer sans être membre.",
    )]


async def verifier_invitations(guild: discord.Guild) -> list:
    permanentes = [i for i in await guild.invites() if i.max_age == 0 and i.max_uses == 0]
    if not permanentes:
        return []
    return [Faille(
        FAIBLE,
        f"{len(permanentes)} invitation(s) permanente(s) et illimitée(s)",
        liste(f"{i.code} (par {i.inviter or 'inconnu'})" for i in permanentes),
        "Paramètres du serveur > Invitations : révoquer les inutiles.",
    )]


async def verifier_onboarding(guild: discord.Guild) -> list:
    onboarding = await guild.onboarding()
    dangereux = set()
    for question in onboarding.prompts:
        for option in question.options:
            for role in option.roles:
                reel = guild.get_role(role.id)
                if reel and any(getattr(reel.permissions, p) for p in [*PERMS_GRAVES, "mention_everyone"]):
                    dangereux.add(reel.name)
    if not onboarding.enabled or not dangereux:
        return []
    return [Faille(
        CRITIQUE,
        "L'accueil du serveur distribue des rôles puissants",
        f"N'importe quel arrivant peut prendre : {liste(dangereux)}.",
        "Paramètres du serveur > Accueil : retirer ces rôles des choix proposés.",
    )]


async def auditer(guild: discord.Guild):
    failles = verifier_reglages(guild) + verifier_roles(guild) + verifier_salons(guild)
    ignorees = []
    for nom, verification, permission in (
        ("AutoMod", verifier_automod, "Gérer le serveur"),
        ("Webhooks", verifier_webhooks, "Gérer les webhooks"),
        ("Invitations", verifier_invitations, "Gérer le serveur"),
        ("Accueil", verifier_onboarding, "Gérer le serveur"),
    ):
        try:
            failles += await verification(guild)
        except discord.Forbidden:
            ignorees.append(f"{nom} (il me manque « {permission} »)")
        except discord.HTTPException as erreur:
            logging.warning("%s : vérification %s impossible : %s", guild.name, nom, erreur)
            ignorees.append(f"{nom} (erreur Discord)")
    return sorted(failles, key=lambda f: f.niveau), ignorees


def construire_embeds(titre: str, failles: list, ignorees: list = ()) -> list:
    if not failles:
        embed = discord.Embed(title=titre, color=0x2ECC71, description="✅ Aucune faille détectée.")
        embeds = [embed]
    else:
        bilan = " · ".join(
            f"{label} : {sum(f.niveau == n for f in failles)}" for n, label in NIVEAUX.items()
        )
        couleur = [0xE74C3C, 0xE67E22, 0xF1C40F, 0x3498DB][failles[0].niveau]
        embeds = [discord.Embed(title=titre, color=couleur, description=bilan)]
        for f in failles:
            nom = f"{NIVEAUX[f.niveau]} — {f.titre}"[:256]
            valeur = f"{f.detail[:500]}\n🔧 **Correction :** {f.correction}"[:1024]
            if len(embeds[-1].fields) >= 25 or len(embeds[-1]) + len(nom) + len(valeur) > 5500:
                embeds.append(discord.Embed(color=couleur))
            embeds[-1].add_field(name=nom, value=valeur, inline=False)
    if ignorees:
        embeds[-1].set_footer(text="Non vérifié : " + ", ".join(ignorees))
    return embeds


def lire_etat() -> dict:
    try:
        return json.loads(FICHIER_ETAT.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def ecrire_etat(etat: dict) -> None:
    FICHIER_ETAT.write_text(json.dumps(etat, indent=2), encoding="utf-8")


def salon_est_prive(salon: discord.TextChannel) -> bool:
    return not any(salon.permissions_for(r).view_channel for r in roles_publics(salon.guild))


class Audit(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.etat = lire_etat()
        self.attentes: dict = {}
        self.verrous: dict = {}

    async def cog_load(self):
        self.audit_regulier.start()

    async def cog_unload(self):
        self.audit_regulier.cancel()
        for attente in self.attentes.values():
            attente.cancel()

    async def alerter(self, guild: discord.Guild):
        async with self.verrous.setdefault(guild.id, asyncio.Lock()):
            failles, _ = await auditer(guild)
            infos = self.etat.setdefault(str(guild.id), {})
            connues = set(infos.get("connues", []))
            nouvelles = [f for f in failles if f.cle not in connues]
            if nouvelles:
                salon = guild.get_channel(infos.get("salon", 0))
                try:
                    if salon is None or not salon_est_prive(salon):
                        salon = await self.bot.fetch_user(guild.owner_id)
                    for embed in construire_embeds(f"🛡️ Nouvelles failles sur {guild.name}", nouvelles):
                        await salon.send(embed=embed)
                except discord.HTTPException as erreur:
                    logging.warning("Alerte non envoyée pour %s : %s", guild.name, erreur)
                    return
            infos["connues"] = [f.cle for f in failles]
            ecrire_etat(self.etat)

    def planifier(self, guild: discord.Guild):
        ancienne = self.attentes.pop(guild.id, None)
        if ancienne:
            ancienne.cancel()

        async def plus_tard():
            await asyncio.sleep(30)
            self.attentes.pop(guild.id, None)
            await self.alerter(guild)

        self.attentes[guild.id] = asyncio.create_task(plus_tard())

    @tasks.loop(hours=INTERVALLE_HEURES)
    async def audit_regulier(self):
        for guild in self.bot.guilds:
            try:
                await self.alerter(guild)
            except Exception:
                logging.exception("Audit de %s en échec", guild.name)

    @audit_regulier.before_loop
    async def avant_audit(self):
        await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        self.planifier(guild)

    @commands.Cog.listener()
    async def on_guild_update(self, _avant, apres):
        self.planifier(apres)

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        self.planifier(role.guild)

    @commands.Cog.listener()
    async def on_guild_role_update(self, _avant, apres):
        self.planifier(apres.guild)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, salon):
        self.planifier(salon.guild)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, _avant, apres):
        self.planifier(apres.guild)

    @commands.Cog.listener()
    async def on_webhooks_update(self, salon):
        self.planifier(salon.guild)

    @commands.Cog.listener()
    async def on_automod_rule_update(self, regle):
        self.planifier(regle.guild)

    @commands.Cog.listener()
    async def on_automod_rule_delete(self, regle):
        self.planifier(regle.guild)

    @commands.Cog.listener()
    async def on_invite_create(self, invitation):
        guild = self.bot.get_guild(invitation.guild.id) if invitation.guild else None
        if guild:
            self.planifier(guild)

    async def refuser_si_pas_admin(self, interaction: discord.Interaction) -> bool:
        if interaction.permissions.administrator:
            return False
        await interaction.response.send_message("Réservé aux administrateurs.", ephemeral=True)
        return True

    @app_commands.command(name="audit", description="Cherche les failles qui permettraient un raid")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def audit(self, interaction: discord.Interaction):
        if await self.refuser_si_pas_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        failles, ignorees = await auditer(interaction.guild)
        for embed in construire_embeds("🛡️ Audit anti-raid", failles, ignorees):
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="alertes", description="Choisit le salon privé qui reçoit les alertes")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def alertes(self, interaction: discord.Interaction, salon: discord.TextChannel):
        if await self.refuser_si_pas_admin(interaction):
            return
        reel = interaction.guild.get_channel(salon.id)
        droits = reel.permissions_for(reel.guild.me)
        if not salon_est_prive(reel):
            message = "❌ Ce salon est visible par les membres : choisis un salon réservé au staff."
        elif not (droits.view_channel and droits.send_messages and droits.embed_links):
            message = "❌ Donne-moi « Voir le salon », « Envoyer des messages » et « Intégrer des liens » ici."
        else:
            self.etat.setdefault(str(reel.guild.id), {})["salon"] = reel.id
            ecrire_etat(self.etat)
            message = f"✅ Les alertes arriveront dans {reel.mention}."
        await interaction.response.send_message(message, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Audit(bot))
