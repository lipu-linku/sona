# Translating

We use NocoDB, essentially a really big spreadsheet, for translations.

## 1. Make a NocoDB account and get access

Our self-hosted NocoDB instance is at https://noco.linku.la. You can make an account with your email. Once you've made your account, ask a maintainer in the [Discord server](https://discord.gg/A3ZPqnHHsy) for access, and we can grant you access to the workspace.

## 2. Start translating!

Select the _sona_ base.

![selecting the sona base](docs/nocodb-sona-base.png)

Under a collection (most likely `words`), select the language you are translating, and fill out the column you want to translate! (Most likely `definition`, but you can translate `etymology` and `commentary` as well.)

![editing the values in a translation](docs/nocodb-edit.png)

Values marked as `stale` were translated from older versions of the English. The status column will automatically change from `untranslated` to `translated` and from `stale` to `translated`, so you don't need to change that value.

If you are reviewing translations, you can change instances of `translated` to `approved`. If an approved translation is edited later, it will go back to `translated` so it can be reviewed again.

## 3. That's it!

Your changes will automatically be synchronized with sona Linku within 24 hours.

Note: A translation doesn't need to get `approved` to show up in sona Linku. It's just an additional piece of information you can use when looking at translations.
