# Consent on the MITA registration page

The production service requires both `MCP_TERMS_URL` and `MCP_PRIVACY_URL`.
Set them to the published HTTPS pages for MITA Finance. For a staging test,
use both settings together when the public pages are available. No legal
review is claimed.

The registration form starts with an unchecked box above the submit button.

> I agree to the Terms of Service. I'm at least 13, or older if my country
> requires it. If I'm under 18, I have my parent's or legal guardian's
> permission.

> The Privacy Policy explains how MITA uses your information.

The links open in separate tabs. The browser and the server both require the
checkbox before creating an account. If it is missing, the message reads
"To create an account, check this box to agree to the Terms of Service and
confirm your age."

The separate analytics option reads "Optional. If you're under 16, leave this off."
It starts unchecked. The service does not collect dates of birth or verify
age or parental permission. The existing sign-in flow shows the links
without asking for registration consent again.
