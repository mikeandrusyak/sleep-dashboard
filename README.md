# Sleep & Environment Dashboard

Інтерактивний дашборд для аналізу сну — об'єднує дані з **Oura Ring**, **Apple Watch** та **ThingSpeak** сенсорів спальні.

## Джерела даних
- **Oura Ring** — sleep score, фази сну, HRV, пульс (Oura API v2)
- **Apple Watch** — тривалість сну, фази, HRV (через Health Auto Export)
- **ThingSpeak** — CO₂, температура, вологість, освітлення, шум, NO₂, VOC, CO

## Технічний стек
- **Python 3.12** + Plotly Dash + Flask
- **SQLite** (persistent storage)
- **APScheduler** — автоматичний збір даних
- **Azure App Service (B1)** — хостинг
- **FHNW GitLab CI/CD** — деплой

---

## Локальний запуск

```bash
# 1. Клонувати репозиторій
git clone <repo-url>
cd ivi

# 2. Створити venv та встановити залежності
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Налаштувати змінні середовища
cp .env.example .env
# Відредагувати .env — додати свої API ключі

# 4. Запустити
python app.py
# → http://localhost:8050
```

---

## Змінні середовища (.env)

| Змінна | Опис |
|--------|------|
| `OURA_TOKEN` | Oura Personal Access Token |
| `THINGSPEAK_CHANNEL_ID` | ID каналу ThingSpeak |
| `THINGSPEAK_READ_KEY` | Read API Key ThingSpeak |
| `APPLE_WEBHOOK_SECRET` | Секрет для Health Auto Export (опційно) |
| `DB_PATH` | Шлях до SQLite бази (default: `/home/data/sleep.db`) |

---

## Налаштування Apple Watch (Health Auto Export)

1. Встановити [Health Auto Export](https://apps.apple.com/app/id1115567069) на iPhone
2. В налаштуваннях → **Automation** → **REST API**
3. URL: `https://<your-app>.azurewebsites.net/webhook/apple`
4. Метод: `POST`
5. Header: `X-Webhook-Secret: <ваш APPLE_WEBHOOK_SECRET>`

---

## Деплой на Azure App Service

### 1. Створити App Service
```bash
az group create --name sleep-dashboard-rg --location westeurope
az appservice plan create --name sleep-plan --resource-group sleep-dashboard-rg --sku B1 --is-linux
az webapp create --name sleep-dashboard --resource-group sleep-dashboard-rg \
  --plan sleep-plan --runtime "PYTHON:3.12"
```

### 2. Persistent storage для SQLite
```bash
az webapp config appsettings set \
  --name sleep-dashboard --resource-group sleep-dashboard-rg \
  --settings DB_PATH="/home/data/sleep.db"
```

### 3. Startup command в Azure Portal
```
bash startup.sh
```

### 4. GitLab CI/CD Variables (Settings → CI/CD → Variables)
| Variable | Значення |
|----------|---------|
| `AZURE_CLIENT_ID` | Service Principal ID |
| `AZURE_CLIENT_SECRET` | Service Principal Secret |
| `AZURE_TENANT_ID` | Azure Tenant ID |
| `AZURE_RESOURCE_GROUP` | `sleep-dashboard-rg` |
| `AZURE_APP_NAME` | `sleep-dashboard` |
| `OURA_TOKEN` | Oura API token |
| `THINGSPEAK_CHANNEL_ID` | ThingSpeak channel ID |
| `THINGSPEAK_READ_KEY` | ThingSpeak read key |

---

## Структура проєкту

```
ivi/
├── app.py                    ← Точка входу (Dash + Flask)
├── config.py                 ← Конфігурація
├── requirements.txt
├── startup.sh                ← Azure startup script
├── .gitlab-ci.yml            ← CI/CD pipeline
├── collector/
│   ├── oura.py               ← Oura API v2 клієнт
│   ├── thingspeak.py         ← ThingSpeak клієнт
│   └── scheduler.py          ← APScheduler (cron задачі)
├── webhook/
│   └── apple_health.py       ← Apple Watch webhook
├── db/
│   ├── models.py             ← SQLite схема + init
│   └── queries.py            ← Pandas запити
└── dashboard/
    ├── layouts.py            ← Dash layout + фільтри
    └── callbacks.py          ← Графіки (4 вкладки)
```


To make it easy for you to get started with GitLab, here's a list of recommended next steps.

Already a pro? Just edit this README.md and make it your own. Want to make it easy? [Use the template at the bottom](#editing-this-readme)!

## Add your files

* [Create](https://docs.gitlab.com/user/project/repository/web_editor/#create-a-file) or [upload](https://docs.gitlab.com/user/project/repository/web_editor/#upload-a-file) files
* [Add files using the command line](https://docs.gitlab.com/topics/git/add_files/#add-files-to-a-git-repository) or push an existing Git repository with the following command:

```
cd existing_repo
git remote add origin https://gitlab.fhnw.ch/ds-data-visualization/ivi_gdv_van/mykhailo-andrusiak/ivi.git
git branch -M main
git push -uf origin main
```

## Integrate with your tools

* [Set up project integrations](https://gitlab.fhnw.ch/ds-data-visualization/ivi_gdv_van/mykhailo-andrusiak/ivi/-/settings/integrations)

## Collaborate with your team

* [Invite team members and collaborators](https://docs.gitlab.com/user/project/members/)
* [Create a new merge request](https://docs.gitlab.com/user/project/merge_requests/creating_merge_requests/)
* [Automatically close issues from merge requests](https://docs.gitlab.com/user/project/issues/managing_issues/#closing-issues-automatically)
* [Enable merge request approvals](https://docs.gitlab.com/user/project/merge_requests/approvals/)
* [Set auto-merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/)

## Test and Deploy

Use the built-in continuous integration in GitLab.

* [Get started with GitLab CI/CD](https://docs.gitlab.com/ci/quick_start/)
* [Analyze your code for known vulnerabilities with Static Application Security Testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)
* [Deploy to Kubernetes, Amazon EC2, or Amazon ECS using Auto Deploy](https://docs.gitlab.com/topics/autodevops/requirements/)
* [Use pull-based deployments for improved Kubernetes management](https://docs.gitlab.com/user/clusters/agent/)
* [Set up protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)

***

# Editing this README

When you're ready to make this README your own, just edit this file and use the handy template below (or feel free to structure it however you want - this is just a starting point!). Thanks to [makeareadme.com](https://www.makeareadme.com/) for this template.

## Suggestions for a good README

Every project is different, so consider which of these sections apply to yours. The sections used in the template are suggestions for most open source projects. Also keep in mind that while a README can be too long and detailed, too long is better than too short. If you think your README is too long, consider utilizing another form of documentation rather than cutting out information.

## Name
Choose a self-explaining name for your project.

## Description
Let people know what your project can do specifically. Provide context and add a link to any reference visitors might be unfamiliar with. A list of Features or a Background subsection can also be added here. If there are alternatives to your project, this is a good place to list differentiating factors.

## Badges
On some READMEs, you may see small images that convey metadata, such as whether or not all the tests are passing for the project. You can use Shields to add some to your README. Many services also have instructions for adding a badge.

## Visuals
Depending on what you are making, it can be a good idea to include screenshots or even a video (you'll frequently see GIFs rather than actual videos). Tools like ttygif can help, but check out Asciinema for a more sophisticated method.

## Installation
Within a particular ecosystem, there may be a common way of installing things, such as using Yarn, NuGet, or Homebrew. However, consider the possibility that whoever is reading your README is a novice and would like more guidance. Listing specific steps helps remove ambiguity and gets people to using your project as quickly as possible. If it only runs in a specific context like a particular programming language version or operating system or has dependencies that have to be installed manually, also add a Requirements subsection.

## Usage
Use examples liberally, and show the expected output if you can. It's helpful to have inline the smallest example of usage that you can demonstrate, while providing links to more sophisticated examples if they are too long to reasonably include in the README.

## Support
Tell people where they can go to for help. It can be any combination of an issue tracker, a chat room, an email address, etc.

## Roadmap
If you have ideas for releases in the future, it is a good idea to list them in the README.

## Contributing
State if you are open to contributions and what your requirements are for accepting them.

For people who want to make changes to your project, it's helpful to have some documentation on how to get started. Perhaps there is a script that they should run or some environment variables that they need to set. Make these steps explicit. These instructions could also be useful to your future self.

You can also document commands to lint the code or run tests. These steps help to ensure high code quality and reduce the likelihood that the changes inadvertently break something. Having instructions for running tests is especially helpful if it requires external setup, such as starting a Selenium server for testing in a browser.

## Authors and acknowledgment
Show your appreciation to those who have contributed to the project.

## License
For open source projects, say how it is licensed.

## Project status
If you have run out of energy or time for your project, put a note at the top of the README saying that development has slowed down or stopped completely. Someone may choose to fork your project or volunteer to step in as a maintainer or owner, allowing your project to keep going. You can also make an explicit request for maintainers.
