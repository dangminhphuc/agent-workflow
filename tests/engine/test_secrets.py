"""The secret scanner and PII masking (spec SP4a §5.4). Every fake secret is assembled at run time."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import List, Tuple

import pytest

from aw.secrets import DEFAULT_PII, SecretHit, default_pii_expressions, mask_pii, scan_secrets

B62 = "a1B2c3D4e5F6g7H8i9J0kLmNoPqRsTuVwXyZ"  # 36 characters
UP16 = "IOSFODNN7EXAMPLE"
VALUE = "x9K!" + "mQ2#vL7p"
DASH = "-" * 5
PII = "[redacted: pii]"


def pem(label: str) -> str:
    return DASH + "BEGIN " + label + DASH


def fake_github() -> str:
    return "ghp_" + "a1B2" * 9


def fake_jwt(signature: str = "SflKxwRJSMeKKF2QT4fw") -> str:
    return ".".join(["ey" + "JhbGciOiJIUzI1NiJ9", "ey" + "JzdWIiOiIxMjM0In0", signature])


def url(password: str, user: str = "admin") -> str:
    return "postgres" + "://" + user + ":" + password + "@db.local:5432/app"


def assign(name: str, sep: str, value: str, quote: str = "") -> str:
    return name + sep + quote + value + quote


def kinds(text: str) -> List[str]:
    return [h.kind for h in scan_secrets(text)]


FOUND: List[Tuple[str, str]] = [
    ("private-key", pem("PRIVATE KEY")),
    ("private-key", pem("RSA PRIVATE KEY")),
    ("private-key", pem("OPENSSH PRIVATE KEY")),
    ("private-key", pem("ENCRYPTED PRIVATE KEY")),
    ("private-key", pem("PGP PRIVATE KEY BLOCK")),
    ("private-key", '  "key": "' + pem("EC PRIVATE KEY") + '\\nMIIB'),
    ("aws", "AKIA" + UP16),
    ("aws", "id=" + "ASIA" + UP16 + ";"),
    ("github", fake_github()),
    ("github", "gho_" + B62),
    ("github", "ghs_" + B62),
    ("github", "github_pat_" + "11ABCDEFG0" + "_" + B62),
    ("github", "https://" + fake_github() + "@github.com/o/r.git"),
    ("slack", "xoxb-" + "123456789012-" + B62[:24]),
    ("slack", "xoxp-" + "1234567890-1234567890-" + B62[:24]),
    ("slack", "xapp-" + "1-A012345-123456-" + B62[:24]),
    ("slack", "https://hooks.slack.com/" + "services/T01234567/B01234567/" + B62[:24]),
    ("google", "AIza" + B62[:35]),
    ("google", "GOCSPX-" + B62[:28]),
    ("google", "ya29." + B62),
    ("stripe", "sk_live_" + B62[:24]),
    ("stripe", "rk_test_" + B62[:24]),
    ("stripe", "whsec_" + B62[:32]),
    ("jwt", fake_jwt()),
    ("jwt", "Authorization: Bearer " + fake_jwt()),
    ("jwt", "v1." + fake_jwt()),
    ("jwt", fake_jwt("") ),
    ("url-password", url(VALUE.replace("#", "%23"))),
    ("url-password", url("hunter2", user="")),
    ("url-password", url("p@ss")),
    ("url-password", "jdbc:" + url("abc?def")),
    ("assignment", assign("password", "=", VALUE)),
    ("assignment", assign("PASSWD", "=", VALUE)),
    ("assignment", assign("export API_TOKEN", "=", VALUE)),
    ("assignment", assign("export API_TOKEN", "=", VALUE, '"')),
    ("assignment", assign("client_secret", ": ", VALUE)),
    ("assignment", assign("client_secret", ": ", VALUE, "'")),
    ("assignment", assign('  "apiKey"', ": ", VALUE, '"') + ","),
    ("assignment", assign('{\\"api_key\\"', ": ", '\\"' + VALUE + '\\"') + "}"),
    ("assignment", assign("DB_PASSWORD_PROD", " = ", VALUE, '"')),
    ("assignment", assign('os.environ["SECRET_KEY"]', " = ", VALUE, '"')),
    ("assignment", assign("password: str", " = ", VALUE, '"')),
    ("assignment", assign("token" + ": Optional[str]", " = ", VALUE, '"')),
    ("assignment", assign("var apiToken string", " = ", VALUE, '"')),
    ("assignment", assign("secret", " := ", VALUE, '"')),
    ("assignment", assign("'token'", " => ", VALUE, "'")),
    ("assignment", assign("spring.secret.value", "=", VALUE)),
    ("assignment", assign("**Password**", ": ", VALUE)),
    ("assignment", assign("**Password:**", " ", VALUE)),
    ("assignment", assign("- token", ": ", VALUE, "`")),
    ("assignment", assign("SECRET_KEY", " = b", VALUE, "'")),
    ("assignment", assign("aws_secret_access_key", "=", "wJalrXUtnFEMI/K7MDENG/" + B62[:18])),
    ("assignment", assign("https://x.test/a?access_token", "=", VALUE) + "&b=1"),
    ("assignment", assign("Server=x;Password", "=", VALUE) + ";Db=y"),
    ("assignment", assign("--password", "=", VALUE)),
    ("assignment", assign("x-api-key", ": ", VALUE)),
    ("assignment", assign("API-KEY", "=", VALUE)),
    ("assignment", assign("password", ": ", "${" + VALUE)),  # `${` never closed
    ("assignment", assign("password" + ": str", "=", VALUE, '"')),
    ("assignment", assign("token" + ": Optional[str]", "=", VALUE, '"')),
    # a padded value is not a type followed by `=`
    ("assignment", assign("secret", ": ", "dGhpcyBzZWNyZXQx" + "=")),
    ("assignment", assign("secret", ": ", "dGhpcyBzZWNyZXQx" + "=") + "  # base64"),
    ("assignment", assign("'secret", ": ", "dGhpcyBzZWNyZXQx" + "=") + "',"),
    # D-090 exempts bare values only: in quotes the same shapes stay secrets
    ("assignment", assign("password", ": ", "Ab3[x9]" + "Qm7#vL", '"')),
    ("assignment", assign("password", "=", "Ab3(x9)" + "Qm7#vL", "'")),
    ("assignment", assign("password", "=", "Qm7vLp.Xk2aZ", '"')),
    ("assignment", assign("password", "=", "correct_horse_battery", '"')),
    ("assignment", assign("password", ": ", "correct_horse_battery", "'")),
    ("assignment", assign("password", ": ", "correct_horse_battery", "`")),
    ("assignment", assign('{\\"token\\"', ": ", '\\"correct_horse_battery\\"') + "}"),
    # D-090: all capitals, digits and mixed case are not exempt
    ("assignment", assign("password", "=", "QMZVLPXKWAZRT")),
    ("assignment", assign("password", "=", "CORRECT_HORSE_BATTERY")),
    ("assignment", assign("password", "=", "correctHorseBattery")),
    ("assignment", assign("password", "=", "correct_horse_9")),
    ("assignment", assign("password", "=", "correct-horse-battery")),
    ("assignment", assign("password", "=", "người_dùng_đặt")),
    # a dotted chain is names only
    ("assignment", assign("password", "=", "config.9Qm7vLpXk")),
    ("assignment", assign("password", "=", "config..Qm7vLpXk")),
    ("assignment", assign("password", "=", ".Qm7vLpXk2aZ")),
    ("assignment", assign("password", "=", "config.value-" + "Qm7vL")),
    ("assignment", assign("password", "=", "config.value." + VALUE)),
    # an exempt beginning does not cover a secret that follows it
    ("assignment", assign("password", "=", "correct_horse" + VALUE)),
    ("assignment", assign("password", "=", "correct_horse_battery" + '"' + VALUE)),
    ("assignment", assign("password", "=", "config.value" + "`" + VALUE)),
    ("assignment", assign("password", "=", "abcdefgh" * 70 + VALUE)),
    # the new placeholders are whole values
    ("assignment", assign("password", "=", "{x}" + VALUE)),
    ("assignment", assign("password", "=", "{password}" + "Qm7vL")),
    ("assignment", assign("password", "=", "$A" + VALUE)),
    ("assignment", assign("password", "=", "$ABCDEFGH" + '"' + VALUE)),
    ("assignment", assign("password", "=", "%s" + VALUE)),
    ("assignment", assign("password", ": ", "{x}" + VALUE, '"')),
    ("assignment", assign("password", ": ", "$A" + VALUE, '"')),
    ("assignment", assign("password", ": ", "%(name)s" + VALUE, '"')),
    ("assignment", assign("password", ": ", "$ABCDEFGH1 " + VALUE, '"')),
    ("assignment", assign("password", ": ", "{abcdefgh1} " + VALUE, '"')),
    ("url-password", url("{x}" + VALUE.replace("#", ""))),
    ("url-password", url("$A" + VALUE.replace("#", ""))),
    ("url-password", url("%s" + "Qm7vL")),
    ("url-password", url("%(name)s" + "Qm7vL")),
    ("url-password", url("Qm7vL" + "{x}")),
    ("url-password", url("{x}{y}")),
    ("url-password", url("$1abc")),
    # the `(`/`[` test reads a bare value only up to the first `;` `&` `,` `#` `'` or `|`
    ("assignment", assign("Server=db;Password", "=", VALUE) + ";Options=(ssl)"),
    ("assignment", assign("password", "=", VALUE) + ";x=f(y)"),
    ("assignment", assign("https://x/?password", "=", VALUE) + "&cb=f(x)"),
    ("assignment", assign('curl -d "password', "=", VALUE) + '&next=[1]"'),
    ("assignment", assign("curl -d password", "=", VALUE) + "&next=[1]"),
    ("assignment", assign("password", "=", VALUE) + ",opts=[1]"),
    ("assignment", assign("export PASSWORD", "=", VALUE) + "&&run(x)"),
    ("assignment", assign("token", "=", VALUE) + "#[x]"),
    ("assignment", assign("password", " = ", VALUE) + "'("),
    *[("assignment", assign("password", "=", "Qm7vLpXk2a" + mark + "f(x)")) for mark in ";&,#'|"],
    # the cut serves the `(`/`[` test only: dotted and lower-case exemptions need the whole value
    *[
        ("assignment", assign("password", "=", head + mark + VALUE))
        for head in ("correct_horse", "config.value")
        for mark in ";&,#'|"
    ],
    ("assignment", assign("password", "=", "new_password)") + ",x=" + VALUE + " ("),
    ("assignment", assign("f(password", "=", "new_password),x=" + VALUE)),
    # a quote still open at the value makes it a quoted one
    ("assignment", assign('docker run -e "DB_PASSWORD', "=", VALUE) + '(x"'),
    ("assignment", assign('cmd: "mysql --password', "=", VALUE) + '[1"'),
    ("assignment", assign('ConnectionString: "Password', "=", VALUE) + ';Server=(local)"'),
    ("assignment", assign('run "x --password', "=", "Qm7vL(Xk2aZ") + '"'),
    ("assignment", assign("run `x --password", "=", "Qm7vL(Xk2aZ") + "`"),
    ("assignment", assign('say \\" then "password', "=", "correct_horse_battery") + '"'),
    ("assignment", assign('"a" "password', "=", "Qm7vLp.Xk2aZ") + '"'),
    ("assignment", 'url = "https://x.test/?access_token' + '=refresh_token"'),
    # placeholders keep their own letter case
    ("assignment", assign("password", "=", "$Qm7vLpXk2a")),
    ("assignment", assign("password", ": ", "$DB_Password2", '"')),
    ("assignment", assign("password", ": ", "{Qm7vLpXk2a}", '"')),
    ("assignment", assign("password", ": ", "%(Qm7vLpXk)s", '"')),
    ("url-password", url("$Qm7vLpXk2a")),
    ("url-password", url("{Qm7vLpXk2a}")),
    ("url-password", url("%(Qm7vLpXk)s")),
    # a closing bracket is set aside only when something on the line opened it
    ("assignment", assign("password", "=", "new_password)")),
    ("assignment", assign("login[password", "=", "new_password)")),
    ("assignment", assign("password", "=", "new_password]") + " ("),
    ("assignment", assign("login(password", "=", VALUE) + ")"),
    # D-091: a default behind a bare call is still read
    ("assignment", assign("password", " = ", 'os.getenv("DB_PASS", "' + VALUE + '")')),
    ("assignment", assign("password", " = ", "os.getenv('DB_PASS','" + VALUE + "')")),
    ("assignment", assign("password", " = ", 'os.environ.get("X") or "' + VALUE + '"')),
    ("assignment", assign("token", " = ", "cfg.get('t') || '" + VALUE + "'")),
    ("assignment", assign("secret", " = ", 'env("X") ?? "' + VALUE + '"')),
    ("assignment", assign("secret", " = ", "env(`X`) ?? `" + VALUE + "`")),
    ("assignment", assign("const token", " = ", "process.env['T'] || `" + VALUE + "`;")),
    ("assignment", assign("token", " = ", 'get(a, get("b", "' + VALUE + '"))')),
    ("assignment", assign("token", " = ", 'str(get("b") or ("' + VALUE + '"))')),
    ("assignment", assign("token", " = ", 'get("b", f"' + VALUE + '")')),
    ("assignment", assign("token", " = ", 'get("b", """' + VALUE + '""")')),
    ("assignment", assign("token", " = ", 'get("a,b", "short", "' + VALUE + '")')),
    ("assignment", assign("token", " = ", 'get("it\'s", "' + VALUE + '")')),
    ("assignment", assign("# don't: token", " = ", "get('b', '" + VALUE + "')")),
    ("assignment", assign("token", ": str = ", 'get("b", "' + VALUE + '")')),
    ("assignment", assign("token", " = ", 'items[0] or "' + VALUE + '"')),
    ("assignment", assign("password", " = ", 'get("b", "{x}' + VALUE + '")')),
    ("assignment", assign("password", " = ", 'get("X", default="' + VALUE + '")')),
    ("assignment", assign("password", " = ", 'get("X", default = "' + VALUE + '")')),
    ("assignment", assign("password", " = ", "get(x, fallback=('" + VALUE + "'))")),
    ("assignment", assign("password", " = ", 'get(x,default=b"' + VALUE + '")')),
    *[
        ("assignment", assign("password", " = ", 'get("X", ' + name + '="' + VALUE + '")'))
        for name in ("DEFAULT", "Fallback", "default_value", "defaultValue", "DefaultValue")
    ],
    # a prefixed token is found whatever the assignment rule says
    ("jwt", assign("token", "=", fake_jwt())),
    ("github", assign("token", "=", "get(" + fake_github())),
    ("assignment", assign("password", ": ", "Optional" + "[str]", '"')),
    ("url-password", url("${" + VALUE.replace("#", ""))),
    # a value followed by `=` is read as a value too, unless what stands there can only be a type
    ("assignment", assign("password", ": ", VALUE.replace("!", "").replace("#", "")) + " => rotated"),
    ("assignment", assign("password", ": ", "Qm7vLpXk2aZ") + " => rotated"),
    ("assignment", assign("password", ": ", "QmzvLpXkwaZ") + " => rotated"),
    ("assignment", assign("password", ": ", "Qm7vLpXk2aZ") + " = old"),
    ("assignment", assign("password", ": ", VALUE) + " = old"),
    ("assignment", assign("token", ": ", "Qm7vLpXk2aZ") + " ="),
    ("assignment", assign("token", ": ", "QmzvLpXkwaZ") + " =   "),
    ("assignment", assign("token", ": ", "QmzvLpXkwaZ") + " == old"),
    ("assignment", assign("secret", ": ", "dGhpcyBzZWNyZXQ" + "=") + " # base64"),
    ("assignment", assign("secret", ": ", "dGhpcyBzZWNyZXQ" + "==")),
    ("assignment", assign("> token", ": ", "abcdefg1")),  # exactly 8 characters, 3.0 bits
]

NOT_FOUND: List[str] = [
    # private-key
    pem("PUBLIC KEY"),
    pem("CERTIFICATE"),
    "Khoá riêng bắt đầu bằng dòng BEGIN PRIVATE KEY.",
    # prefixed tokens
    "AKIA" + UP16[:10],
    "xAKIA" + UP16,
    "AKIA" + UP16 + "MORE",
    "ghp_" + "a1B2",
    "gh_" + B62,
    "xoxb-your-token-here",
    "AIza" + B62[:10],
    "pk_live_" + B62[:24],
    "sk_live_xxx",
    "task_test_" + B62[:24],
    # jwt
    "ey" + "JhbGciOiJIUzI1NiJ9",
    "version 1.2.3 của aw.secrets.scan_secrets",
    # url-password
    "https://example.com:8080/a@b",
    "http://localhost:3000?email=a@example.com",
    "git+ssh://git@github.com/o/r.git",
    url("<password>"),
    url("${DB_PASSWORD}"),
    url("****"),
    # assignment: placeholders, short, low entropy
    "password = ${DB_PASSWORD}",
    "password: <mật-khẩu-của-bạn>",
    'token: "<your-token-here>"',
    "token: ${{ secrets.GITHUB_TOKEN }}",
    "secret: [redacted: secret]",
    "password: ********",
    "password: **************.",
    "password: abc123",
    "token: aaaaaaaaaaaa",
    "max_tokens: 4096",
    "password:",
    "password:" + "\nabcdefgh12345",
    # ordinary engine files
    "> [redacted: secret]",
    "Người dùng quên password thì phải đặt lại qua email.",
    "Password: người dùng tự đặt lại.",
    "Secret: không được lưu ở đâu cả",
    '  "src/auth/token.py": "sha256:' + "ab12" * 16 + '",',
    '  "digest": "sha256:' + "ab12" * 16 + '",',
    "Base: " + "0123456789abcdef" * 2 + "01234567",
    "code:src/auth/token.py#L10-L20",
    "test:tests/test_token.py::test_refresh_expired",
    "test:tests/auth.py::TestToken::test_refresh_expired",
    "doc:docs/secrets.md#rotating-secrets",
    "| `Secrets / config` | secret ghi cứng; mặc định an toàn |",
    "## NOTICE-1",
    # comparisons are not assignments
    assign("if password", " == ", VALUE, '"') + ":",
    assign("if password", " != ", VALUE, '"') + ":",
    assign("if (token", " === ", VALUE, '"') + ") {",
    assign("if (token", " !== ", VALUE, '"') + ") {",
    assign("config.secret.value", " == ", VALUE, '"'),
    # type annotations
    "password" + ": Optional[str]",
    "def login(user: str, password" + ": Optional[str]) -> None:",
    "    token" + ": Dict[str, int]",
    "    secret" + ": t.Optional[str] # ghi chú",
    "    token" + ": Optional[str] = None",
    "    password" + ": SecretStr[Any] = field()",
    "    token" + ": VeryLongTypeName = None",
    "    token" + ": Optional[str]=None",
    "    token" + ": Optional[str] | None = None",
    "def f(password" + ": Optional[str], other: int):",
    "def f(password" + ": Optional[str]):",
    "password" + ": Optional[str];  ",
    # D-090: a bare value that is code
    "token" + " = request.headers.get(key)",
    "token" + ' = request.headers["Authorization"]',
    "token" + " = os.environ[name]",
    "password" + " = hash_password(raw)",
    assign("password", ": ", "Ab1[x]" + "#Qm7vL9"),  # an accepted miss
    assign("password", "=", "Qm7vL(" + VALUE),  # an accepted miss
    "token" + " = self.config.refresh_token",
    "token" + ": settings.Auth.TokenV2,",
    "password" + " = new_password",
    "password" + " = new_password;",
    "Password: " + "authentication bắt buộc",
    "Token: " + "refresh_token.",
    "https://x.test/?access_token" + "=refresh_token",
    # D-090: bare or quoted placeholders
    "password" + " = {password}",
    "password" + ': "{db_password}"',
    "password" + " = $DB_PASSWORD",
    "password" + ' = "$DB_PASSWORD2";',
    "password" + ' = "%(password)s"',
    "password" + " = %(password)s",
    url("{password}", user="{user}"),
    url("$DB_PASS2", user="deploy"),
    url("%s", user="%s"),
    url("%(password)s"),
    # D-091: what a bare call is given as a name, a short or a placeholder default stays clean
    "token" + ' = os.getenv("OPENAI_API_KEY")',
    "token" + ' = headers["Authorization"]',
    "token" + ' = get(key, "short")',
    "token" + ' = get(key, "${DEFAULT_TOKEN}")',
    "token" + " = get(key, '<your-token-here>')",
    "token" + ' = get(key) or "{default_token}"',
    "token" + ' = get(key) ?? "$DEFAULT_TOKEN"',
    "token" + ' = get(key) || "********"',
    "token" + ' = get(key, "aaaaaaaaaaaa")',
    "token" + ' = line.split(",").pop_value()',
    "token" + ' = get(key, timeout=5, scope="repository.read")',
    "password" + ' = get(x), host="db.example.com"',
    *[
        "token" + " = get(key, " + name + '="repository.read")'
        for name in ("my_default", "defaults", "default_scope", "fallbacks")
    ],
    "token" + ' = get(key, default="${DEFAULT_TOKEN}")',
    "token" + ' = get(key, x) if name == "Authorization" else y != "Authorization"',
    "token" + ' = for_each(x) if y == "Authorization" else None',
    'get(key, "' + VALUE + '"); token' + " = get(key)",  # the string stands before the assignment
    # code stays clean
    "token" + " = get(key)",
    "token" + ' = headers["x"]',
    "token" + " = os.environ[name]",
    "token" + ' = os.environ["OPENAI_API_KEY"]',
    '{"password": get_secret(name)}',
    '"password": settings.auth.password,',
    '{"user": "a", "token": os.environ[name]}',
    '"a \\" b" token' + " = get(key)",
    "login(password" + "=new_password)",
    "login(user, password" + "=new_password);",
    "items[password" + "=new_password]",
    "d = {password" + ": new_password}",
    "run(f(password" + "=self.config.password))",
    "connect(password" + "=new_password, host=h)",
    "password" + "=ab(;" + VALUE,  # an accepted miss
    'docker run -e "DB_PASSWORD' + '=$DB_PASSWORD"',
]


# The ids are the kind and the position, never the text: a test name goes into the evidence the engine keeps, and
# a name made of a secret-looking line would be refused there (INV-015).
@pytest.mark.parametrize("kind,text", FOUND, ids=["%s-%d" % (kind, n) for n, (kind, _) in enumerate(FOUND)])
def test_found(kind: str, text: str) -> None:
    assert kind in kinds(text)


@pytest.mark.parametrize("text", NOT_FOUND, ids=["not-found-%d" % n for n in range(len(NOT_FOUND))])
def test_not_found(text: str) -> None:
    assert scan_secrets(text) == []


def test_a_telling_user_name_is_still_read_as_an_assignment() -> None:
    # the URL rule accepts the placeholder; the assignment rule reads the user name and what follows
    assert kinds(url("$TOKEN2", user="x-access-token")) == ["assignment"]


def test_this_file_holds_nothing_the_scanner_finds() -> None:
    assert scan_secrets(Path(__file__).read_text(encoding="utf-8")) == []


def test_placeholder_not_flagged() -> None:
    assert scan_secrets("password = ${DB_PASSWORD}\n") == []


def test_low_entropy_not_flagged() -> None:
    assert scan_secrets("token: aaaaaaaaaaaa\n") == []


def test_hit_has_no_value() -> None:
    hits = scan_secrets(fake_github() + "\n" + assign("token", "=", fake_github()))
    assert hits
    assert "a1B2" not in repr(hits) and "a1B2" not in str(hits)


def test_line_numbers_follow_newlines_only() -> None:
    text = "a\r\nb c\x0c\r\n" + fake_github() + "\r\n\n" + assign("secret", "=", VALUE) + "\n"
    assert scan_secrets(text) == [SecretHit(3, "github"), SecretHit(5, "assignment")]


def test_several_secrets_on_one_line() -> None:
    line = " ".join(["AKIA" + UP16, "sk_live_" + B62[:24], assign("token", "=", "gho_" + B62)])
    assert kinds(line) == ["aws", "github", "stripe", "assignment"]


def test_second_assignment_on_a_line_is_seen() -> None:
    assert kinds("token=abc " + assign("password", "=", VALUE)) == ["assignment"]
    assert kinds(url("<x>") + " " + url(VALUE.replace("#", ""))) == ["url-password"]


def test_one_hit_per_line_and_kind() -> None:
    assert scan_secrets(fake_github() + " " + fake_github()) == [SecretHit(1, "github")]


@pytest.mark.parametrize(
    "unit",
    ["a", "token", "token=", "password: ", "secret.", "ey" + "J", "ey" + "J.", "-ey" + "J", "://a:", "://",
     "x@", "a.", "a@a.", "1 ", "1", "1111 ", "{{pii:", "{{", "xoxb-", "ghp_", "-----BEGIN ", "*", " "],
)
def test_large_inputs_stay_fast(unit: str) -> None:
    text = unit * (200_000 // len(unit))
    start = time.perf_counter()
    scan_secrets(text)
    mask_pii(text, DEFAULT_PII, True)
    mask_pii(text, [], False)
    # generous for a slow machine; a quadratic expression takes minutes on this much text
    assert time.perf_counter() - start < 30.0


@pytest.mark.parametrize(
    "head,unit",
    [
        ("token" + " = f(x", ',"$ABCDEFGHIJ"'),
        ("", "token" + '="$ABCDEFGHIJ",'),
    ],
)
def test_many_strings_on_one_line_stay_linear(head: str, unit: str) -> None:
    # so large that copying the rest of the line for each string takes minutes, and one pass seconds
    text = head + unit * (6_400_000 // len(unit))
    start = time.perf_counter()
    assert scan_secrets(text) == []
    assert time.perf_counter() - start < 40.0


def test_default_pii_expressions() -> None:
    expressions = default_pii_expressions()
    assert len(expressions) == 4 and expressions[-1] == "luhn 13-19"
    assert all(re.compile(e) for e in expressions[:-1])


def test_default_pii_value() -> None:
    assert DEFAULT_PII == ("default",)


def test_luhn() -> None:
    assert mask_pii("4111 1111 1111 1111", ["default"], True) == PII


@pytest.mark.parametrize(
    "text",
    [
        "nam.tran+aw@example.com.vn",
        "nguyễn@ví-dụ.vn",
        "0912345678",
        "0912 345 678",
        "0912.345.678",
        "+84.912.345.678",
        "091-234-5678",
        "+84912345678",
        "+84 91 234 5678",
        "012345678901",
        "4111111111111111",
        "4111-1111-1111-1111",
        "3782 822463 10005",
        "4222222222222",
    ],
)
def test_pii_masked(text: str) -> None:
    assert mask_pii("a: " + text + ".", DEFAULT_PII, True) == "a: " + PII + "."


@pytest.mark.parametrize(
    "text",
    [
        "4111 1111 1111 1112",
        "sha256:" + "ab12" * 16,
        "a4111111111111111b",
        "commit " + "0123456789abcdef" * 2 + "01234567",
        "12345678901",
        "1234567890123456789012",
        "091234567",
        "@types/node và aw@2.0.0",
        "REQ-12 ở dòng L10-L20, ngày 2026-11-29",
        PII,
        "tỉ lệ 0.123456789",
        "giá 12.0912345678",
        "id 550e8400-e29b-41d4-a716-446655440000",
        "run-123456789012",
        "123456789012-abc",
    ],
)
def test_pii_left_alone(text: str) -> None:
    assert mask_pii(text, DEFAULT_PII, True) == text


@pytest.mark.parametrize("before", ["name,", "name.", ",", ".", "1,", "giá 12,"])
@pytest.mark.parametrize("number", ["0912345678", "+84912345678"])
def test_phone_after_punctuation_is_masked(before: str, number: str) -> None:
    assert mask_pii(before + number, DEFAULT_PII, True) == before + PII


def test_card_next_to_other_numbers() -> None:
    assert mask_pii("mã 123 4111 1111 1111 1111 456", DEFAULT_PII, True) == "mã 123 " + PII + " 456"


def test_adjacent_matches_each_masked() -> None:
    assert mask_pii("a@x.vn, 0912345678", DEFAULT_PII, True) == PII + ", " + PII


def test_overlapping_matches_give_one_mark() -> None:
    assert mask_pii("0912345678@x.vn", DEFAULT_PII, True) == PII


def test_custom_patterns() -> None:
    assert mask_pii("mã NV-0042, a@x.vn", [r"NV-\d{4}"], True) == "mã " + PII + ", a@x.vn"
    assert mask_pii("NV-0042 a@x.vn", ["default", r"NV-\d{4}"], True) == PII + " " + PII


def test_pattern_matching_nothing_inserts_nothing() -> None:
    assert mask_pii("abc", ["z*"], True) == "abc"


def test_bad_pattern() -> None:
    with pytest.raises(ValueError, match="mẫu thứ 2"):
        mask_pii("abc", ["default", "("], True)


def test_agent_mark_masked() -> None:
    assert mask_pii("gọi {{pii: anh Nam}} nhé", [], True) == "gọi [redacted: pii] nhé"


@pytest.mark.parametrize(
    "text,masked,plain",
    [
        ("{{pii: A}} và {{pii:B}}", PII + " và " + PII, "A và B"),
        ("x {{pii: anh\nNam}} y", "x " + PII + " y", "x anh\nNam y"),
        ("x {{pii: a {{pii: b}} c}} y", "x " + PII + " y", "x a b c y"),
        ("x {{pii: a {{v}} c}} y", "x " + PII + " y", "x a {{v}} c y"),
        ("{{ PII : Nam }}.", PII + ".", "Nam ."),
        ("{{{pii: Nam}}}", "{" + PII + "}", "{Nam}"),
        ("{{pii: a@x.vn}}", PII, "a@x.vn"),
        ("giữ {{ biến }} này", "giữ {{ biến }} này", "giữ {{ biến }} này"),
        # an unclosed mark hides the rest of its paragraph
        ("x {{pii: anh Nam\nở Huế\n\nsau", "x " + PII + "\n\nsau", "x anh Nam\nở Huế\n\nsau"),
        ("{{pii: Nam\r\n\r\nsau", PII + "\r\n\r\nsau", "Nam\r\n\r\nsau"),
    ],
)
def test_marks(text: str, masked: str, plain: str) -> None:
    assert mask_pii(text, [], True) == masked
    assert mask_pii(text, [], False) == plain


def test_disabled_keeps_pattern_matches() -> None:
    assert mask_pii("a@x.vn {{pii: Nam}}", DEFAULT_PII, False) == "a@x.vn Nam"
