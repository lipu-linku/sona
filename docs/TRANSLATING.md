# Translating

We use Grist, essentially a really big spreadsheet, for translations.

## 1. Make a Grist account and get access

Our self-hosted Grist instance is at https://grist.linku.la. You can make an account with your email. Once you've made your account, ask a maintainer in the [Discord server](https://discord.gg/A3ZPqnHHsy) for access to the languages you want to translate.

## 2. Start translating!

Open the _sona_ document.

![opening the sona document](grist-sona-document.png)

Open the page of a collection (most likely `words`), select the language you are translating in the list on the left, and fill out the column you want to translate! (Most likely `definition`, but you can translate `etymology` and `commentary` as well.)

![editing a French definition](grist-edit.png)

Values marked as `stale` were translated from older versions of the English. The status column will automatically change from `untranslated` to `translated` and from `stale` to `translated`, so you don't need to change that value.

If you are reviewing translations, you can change instances of `translated` to `approved`. If an approved translation is edited later, it will go back to `translated` so it can be reviewed again.

## 3. That's it!

Your changes will automatically be synchronized with sona Linku within 24 hours.

Note: A translation doesn't need to get `approved` to show up in sona Linku. It's just an additional piece of information you can use when looking at translations.
