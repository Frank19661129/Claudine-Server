# Azure AD Setup voor Claudine Server

Deze guide helpt je om Claudine Server te configureren voor Office 365 Calendar integratie via Device Code Flow.

## Waarom Device Code Flow?

Device Code Flow is ideaal voor gebruikers zonder technische kennis. De gebruiker:
1. Start de authenticatie in de app
2. Krijgt een code en URL te zien (bijv. `microsoft.com/devicelogin`)
3. Opent de URL op een ander apparaat (telefoon, tablet, PC)
4. Voert de code in en logt in met Microsoft account
5. Klaar! App is geautoriseerd zonder API keys of secrets

## Stap 1: Azure AD App Registratie

### 1.1 Naar Azure Portal

1. Ga naar [Azure Portal](https://portal.azure.com)
2. Zoek naar "Azure Active Directory" of "Microsoft Entra ID"
3. Klik in het menu links op **App registrations**
4. Klik op **+ New registration**

### 1.2 App Configureren

**Basic settings:**
- **Name**: `Claudine Voice Assistant` (of een andere naam)
- **Supported account types**: Kies één van:
  - `Accounts in any organizational directory (Any Azure AD directory - Multitenant)` - voor werk accounts
  - `Accounts in any organizational directory and personal Microsoft accounts` - voor werk EN persoonlijke accounts (aanbevolen)
  - `Personal Microsoft accounts only` - alleen persoonlijke accounts
- **Redirect URI**: Laat leeg (niet nodig voor Device Code Flow)

Klik op **Register**.

### 1.3 Client ID Kopiëren

Op de Overview pagina van je app:
1. Kopieer de **Application (client) ID**
2. Bewaar deze, je hebt hem straks nodig voor de `.env` file

> **Voorbeeld**: `12345678-1234-1234-1234-123456789abc`

## Stap 2: API Permissions Configureren

### 2.1 Permissions Toevoegen

1. Klik in het menu links op **API permissions**
2. Klik op **+ Add a permission**
3. Kies **Microsoft Graph**
4. Kies **Delegated permissions**

### 2.2 Benodigde Permissions

Zoek en selecteer de volgende permissions:

- ✅ **Calendars.ReadWrite** - Voor het aanmaken en bewerken van agenda items
- ✅ **offline_access** - Voor refresh tokens (blijven ingelogd)
- ✅ **User.Read** - Voor gebruikersinfo (naam, email)

Klik op **Add permissions**.

### 2.3 Admin Consent (optioneel)

Als je een **werk account** gebruikt en de app voor meerdere gebruikers in je organisatie wilt gebruiken:

1. Vraag je IT admin om **Grant admin consent** te klikken
2. Alle gebruikers in de organisatie kunnen dan de app gebruiken zonder zelf toestemming te geven

Voor **persoonlijke accounts** is dit niet nodig.

## Stap 3: Public Client Flow Inschakelen

Device Code Flow vereist dat de app als "Public Client" is geconfigureerd:

1. Klik in het menu links op **Authentication**
2. Scroll naar beneden naar **Advanced settings**
3. Onder **Allow public client flows**: Zet de toggle op **Yes**
4. Klik op **Save**

## Stap 4: Token Encryption Key Genereren

Voor het veilig opslaan van tokens heb je een encryption key nodig:

### WSL/Linux/Mac:
```bash
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### Windows PowerShell:
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Dit genereert iets zoals:
```
vZ8h4N_fF5xK9Qw2E3rT6yU7iO0pA1sD2fG4hJ5kL8zX9cV0bN==
```

**Bewaar deze key veilig!** Als je deze kwijtraakt, moet iedereen opnieuw inloggen.

## Stap 5: Environment Variabelen Configureren

### 5.1 .env File Aanmaken

Maak een `.env` file in de `server/` directory:

```bash
cd ~/claudine/server
nano .env
```

### 5.2 Configuratie

Plak de volgende configuratie (vervang de placeholders):

```env
# Azure AD Configuration
AZURE_CLIENT_ID=12345678-1234-1234-1234-123456789abc
AZURE_TENANT_ID=common
AZURE_AUTHORITY=https://login.microsoftonline.com/common

# Token Encryption
TOKEN_ENCRYPTION_KEY=vZ8h4N_fF5xK9Qw2E3rT6yU7iO0pA1sD2fG4hJ5kL8zX9cV0bN==

# Server
HOST=0.0.0.0
PORT=8000
```

**Let op:**
- Vervang `AZURE_CLIENT_ID` met jouw Application (client) ID uit stap 1.3
- Vervang `TOKEN_ENCRYPTION_KEY` met de key uit stap 4
- `AZURE_TENANT_ID` kan blijven op `common` voor multi-tenant support

### 5.3 .env Beveiligen

De `.env` file bevat gevoelige informatie. Zorg dat deze NIET in Git komt:

```bash
# Check of .env in .gitignore staat
cat .gitignore | grep .env
```

Als `.env` er niet in staat, voeg hem toe:

```bash
echo ".env" >> .gitignore
```

## Stap 6: Server Herstarten

Start de Docker container opnieuw om de nieuwe configuratie te laden:

```bash
cd ~/claudine/server
docker-compose down
docker-compose up -d
```

Check of de server draait:

```bash
curl http://localhost:8001/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "Claudine Server",
  "components": {
    "api": "operational",
    "o365_auth": "ready"
  }
}
```

## Stap 7: Test Authentication Flow

### 7.1 Start Device Flow

```bash
curl -X POST http://localhost:8001/api/auth/start | python3 -m json.tool
```

Je krijgt een response zoals:
```json
{
  "user_code": "ABC123XYZ",
  "verification_uri": "https://microsoft.com/devicelogin",
  "expires_in": 900,
  "interval": 5,
  "message": "To sign in, use a web browser to open the page https://microsoft.com/devicelogin and enter the code ABC123XYZ to authenticate."
}
```

### 7.2 Autorisatie Voltooien

1. Open `https://microsoft.com/devicelogin` in een browser
2. Voer de code `ABC123XYZ` in
3. Log in met je Microsoft account
4. Geef toestemming aan Claudine Voice Assistant

### 7.3 Check Status

Terwijl de browser open is, check in een andere terminal of de autorisatie is voltooid:

```bash
# Gebruik de device_code uit de response van stap 7.1
curl -X POST http://localhost:8001/api/auth/status \
  -H "Content-Type: application/json" \
  -d '{"device_code": "DEVICE_CODE_HIER"}'
```

Als je nog aan het inloggen bent:
```json
{
  "success": false,
  "error": "authorization_pending",
  "error_description": "User has not yet completed authorization"
}
```

Als het gelukt is:
```json
{
  "success": true,
  "message": "Successfully authenticated with Office 365",
  "user": "frank@example.com"
}
```

### 7.4 Check Auth Status

```bash
curl http://localhost:8001/api/auth/info
```

Response:
```json
{
  "authenticated": true,
  "user": "frank@example.com"
}
```

## Stap 8: API Documentatie

De volledige API documentatie is beschikbaar via Swagger UI:

**Open in browser:** http://localhost:8001/docs

Hier kun je alle endpoints uitproberen, inclusief:
- `/api/auth/start` - Start device flow
- `/api/auth/status` - Check authorization status
- `/api/auth/info` - Current auth status
- `/api/auth/logout` - Remove tokens

## Troubleshooting

### Error: "PLACEHOLDER" client ID

**Probleem:** Je ziet een error over "PLACEHOLDER" in de logs.

**Oplossing:** Je hebt de `.env` file nog niet correct geconfigureerd. Volg stap 5 opnieuw.

### Error: "AADSTS7000218: Invalid client"

**Probleem:** Azure AD accepteert de client_id niet.

**Oplossing:**
1. Check of de `AZURE_CLIENT_ID` in `.env` correct is
2. Check of je de app hebt geconfigureerd als "Public Client" (stap 3)

### Error: "AADSTS65001: User consent required"

**Probleem:** Permissions zijn niet goed geconfigureerd.

**Oplossing:**
1. Check of je de juiste permissions hebt toegevoegd (stap 2)
2. Als je een werk account gebruikt, vraag admin consent

### Tokens verlopen telkens

**Probleem:** Je moet steeds opnieuw inloggen.

**Oplossing:**
1. Check of `offline_access` permission is toegevoegd
2. Check of de `TOKEN_ENCRYPTION_KEY` niet steeds verandert (moet vast zijn in `.env`)

### Server kan tokens niet opslaan

**Probleem:** Error over `/app/data/tokens.enc` write permissions.

**Oplossing:**
```bash
# Maak data directory aan met juiste permissions
mkdir -p ~/claudine/server/data
chmod 755 ~/claudine/server/data
```

Update `docker-compose.yml` om data directory te mounten:
```yaml
volumes:
  - ./app:/app/app
  - ./data:/app/data  # Add this line
```

Herstart container:
```bash
docker-compose down && docker-compose up -d
```

## Volgende Stappen

✅ Azure AD app geconfigureerd
✅ Authentication flow getest
🔜 Calendar API implementatie
🔜 Voice app integratie

Voor vragen, check de logs:
```bash
docker logs claudine-server -f
```
