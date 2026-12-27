# The support mailbox: who writes, what is promised, what is deleted

For whoever answers `support@`, `privacy@` and `info@mitafinance.com`. The owner
decided the periods on 2026-12-24 and asked for a safe check of who is writing;
the check below is the proposal for it. The lawyer has not seen this page.

| Promise | From when |
|---|---|
| An answer within **3 business days** | the day the mail came |
| An account deleted within **7 days** | the day the person has proved that it is theirs |
| A copy of one's data within **a month** | the day the mail came (the law's period) |
| Mails kept up to **12 months** | the last message of the conversation |

## Is it really the owner of the account?

A sender's address can be forged. A mail that *says* it comes from
`anna@example.com` proves nothing. Whoever can read a mail sent *to*
`anna@example.com` has the mailbox.

So for a deletion, a new password and a copy of the data, always both:

1. **Write a new mail** to the address the account is registered with. Type the
   address, don't press "Reply": an answer can go somewhere else. Put a code of
   eight random digits into it.
2. **Wait for the answer with that code.** It counts from that address only. This
   is the day the 7 days begin.

No answer within 14 days: nothing is changed, and the request ends.

| Case | What to do |
|---|---|
| The request comes from another address | Say that it has to come from the registered one. Never say whether an account exists |
| They can't use the registered address any more | No password, no data, no deletion for now. A mailbox is the only proof MITA has. Ask Claude and the lawyer before promising anything |
| A parent writes that a child under 13 has an account | The same check at the child's registered address, then delete it the same day |
| Somebody sends a password, a card number or a photo of a document | Don't use it. Delete the mail, and ask them to change that password |

## The answers

> **Subject: Your MITA account**
> We received a request to delete the MITA account registered with this address.
> To confirm that the account is yours, reply to this email with the code
> 4821 7730. We'll delete the account within 7 days of your reply. This can't be
> undone. If you didn't ask for this, ignore this email, and nothing changes.

For a password: "…to set a new password for…", and "We'll then send you a new
password." For a copy: "…to send you a copy of what MITA keeps about you."

> **Deleted:** We've deleted your MITA account and everything in it. Copies in our
> backups expire within 30 days. You can delete your ChatGPT conversations in
> ChatGPT.

> **New password:** Your new MITA password: `…`. Keep it in a password manager and
> delete this email. ChatGPT will ask you to connect MITA again.

> **From another address:** To protect your information, we can only help when you
> write from the address you registered with.

## Doing it

With a temporary key and a tunnel ([the plan](production-own-project.md), step 7),
from a checkout, `DATABASE_URL` from the password manager:

```bash
python scripts/mcp/delete_account.py               # shows what would go
python scripts/mcp/delete_account.py --delete      # deletes it, for good
python scripts/mcp/answer_request.py password      # a new one, shown once
umask 077; python scripts/mcp/answer_request.py copy > copy.json
```

Afterwards the key is removed from Railway, and `copy.json` from the Mac. **The
mail with a password is deleted from "Sent" and from the trash at once.**

A weak spot: a person can't change that password themselves. There is no page for
it, and "Forgot password" does not work ([README](README.md), "Found on the
way"). A page for it is the better way, with its own mail service. Not built.

## Cleaning up: on the 15th of every month

Nothing deletes a mail by itself. IONOS's
[rules](https://www.ionos.co.uk/help/index.php?id=19651) act when a mail arrives,
and its "Clean up" removes only what was already marked as deleted
([help](https://email.ionos.de/appsuite/help/l10n/en_GB/ox.appsuite.user.sect.email.manage.expungefolder.html)).

**Every time a conversation is finished:** move it, with your own answers, into a
folder named after the month of its last message: `2027-01`. A new message in it
moves it to the new month.

**On the 15th, in each of the three mailboxes:**

1. Delete the folder of **next month, one year back**: on December 15, 2027 the
   folder `2027-01`. What is in it is then ten and a half to eleven and a half
   months old.
2. Inbox, Sent and Spam: sort by date, and delete everything as old as that. (A
   search leaves Trash and Spam out, so sort and look.)
3. Trash → "Empty folder". For 14 more days a mail can be
   [brought back](https://email.ionos.de/appsuite/help/l10n/en_GB/ox.appsuite.user.sect.email.remove.undelete.html),
   then it is gone. That is why this happens on the 15th and not on the 30th.
4. Copies elsewhere: a mail program that keeps its own (POP3, "On My Mac"),
   downloaded attachments, exported mails, a paid mail archive at IONOS. Better
   not to have any.
5. Write down the date and which folder was deleted, nothing about the people.

**The first time: November 15, 2027**, the folder `2026-12`. If the mailboxes hold
older mails already, delete those before the policy is published.

A dispute or a request of an authority can make it necessary to keep a mail
longer. The policy does not say so: ask the lawyer before publishing.
