package com.zeelin.xianyu.client

import android.util.Base64
import okhttp3.Dns
import okhttp3.OkHttpClient
import org.json.JSONObject
import org.openziti.Ziti
import org.openziti.ZitiContext
import org.openziti.identity.Enroller
import timber.log.Timber
import java.io.ByteArrayInputStream
import java.net.URI
import java.security.KeyStore
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import java.util.concurrent.TimeUnit
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509TrustManager

object ZitiTransportManager {

    private const val IDENTITY_FORMAT_JSON = "identity_json"
    private const val IDENTITY_FORMAT_PKCS12_BASE64 = "pkcs12_base64"
    private val EMPTY_PASSWORD = charArrayOf()
    private val lock = Any()
    private var activeContext: ZitiContext? = null
    private var activeFingerprint: String = ""

    @Suppress("SpellCheckingInspection")
    private val CONTROLLER_CA_CHAIN_PEM = """
-----BEGIN CERTIFICATE-----
MIIF9jCCA96gAwIBAgIQMVpMYFccITuE616tlpr4zjANBgkqhkiG9w0BAQsFADCB
jzELMAkGA1UEBhMCVVMxEjAQBgNVBAcTCUNoYXJsb3R0ZTETMBEGA1UEChMKTmV0
Rm91bmRyeTEQMA4GA1UECxMHQURWLURFVjFFMEMGA1UEAww8Vk0tMC0xNC11YnVu
dHUtc2lnbmluZy1pbnRlcm1lZGlhdGVfZ3JhbmRwYXJlbnRfaW50ZXJtZWRpYXRl
MB4XDTI2MDUwNzA3MTg0MloXDTM2MDUwNDA3MTk0MVowdjELMAkGA1UEBhMCVVMx
EjAQBgNVBAcTCUNoYXJsb3R0ZTETMBEGA1UEChMKTmV0Rm91bmRyeTEQMA4GA1UE
CxMHQURWLURFVjEsMCoGA1UEAxMjVk0tMC0xNC11YnVudHUtc2lnbmluZy1pbnRl
cm1lZGlhdGUwggIiMA0GCSqGSIb3DQEBAQUAA4ICDwAwggIKAoICAQDV5cIxQqdj
+C99YKEEcejk0zMRsMwjeAV/LXdPFzqH2mGHjLCpHIbHO+c7RWTxsH1qQF+hJXPk
s33yH1fYyWUG7FGam8mv0BhNbXHwKBP9p/s1q/7L6oq2B8bR0IvwYx+R363cQcl3
yBKL/zWDGOU6nukjKgCBz9WivFMdXeKJS5jeWrU6f1dS2m2eS1mqLeZVH3Bzq2c2
ojGjcXQv7COuHLPrILiBmZsiT/4Ir2MyHVpAf+G+WaW2MMb7q5of/3nwvPtgIAM0
GqqmfGAQzcz7V+ekf8hvSjNKIJgRdymXYA4kqtViuSj0rkrLhKf/dzNPnX4DOfoH
1SmpsdKGdSPRMXPuXBiUXTXdosWvYIGVGTW6YC9yPkb7t6L/aDBaL1QRSffxWyoL
Ne+FkRfzAMv4EyFkh0m2UVU74MdChB1B/28rTza568c6oLy656f9aJYsoP9RPk1i
+NkBkz3cs4oykx8tUQAro7fHy7GR5NIcYXVt7LSeYkPHgeV7OQQEb4oyUJGwyJ+f
gjYm0CAuoHuYB+lHsOZwzbmHp+BzzKBC7BTdbXmA3eJRdPlU985MsnshJocZw4T+
p45Z1Mqr1rQCeA5+6uQpK3UnXpyba/YJoGIXIjDY4XCJdxLmIVi61zzvAB1TZM3Y
sv+Nr9MmxtQSgyvIjUmTh3QoRwsTZn90oQIDAQABo2YwZDAOBgNVHQ8BAf8EBAMC
AYYwEgYDVR0TAQH/BAgwBgEB/wIBATAdBgNVHQ4EFgQUwVPDfKW6oIBBG7XwOPVC
YxM1kP8wHwYDVR0jBBgwFoAUEO662Ph8AV3tHGAQcnvr14zoFU4wDQYJKoZIhvcN
AQELBQADggIBAAL2p/c1a+hGpZyDGZCp18t0uryWtohRuOuNCu4S8hy/PlZEOe0Z
S778P9yMCwooG1BxDv3Jq7ROoLJ6OQo0uA5pR2kba4HvWdVbfTyyPo7002cNfEzO
Dt+vqvApqShWuf7kY9QwNNEN8+yX39S7BhYbwOZdlAI7G7AXRkOwJ+wJuRdGFiA+
liNCmCWHh+LaSfVlmtdPLsWuU2x4nWSX5lM652KeNadX6eKfwImWyT540/fvxMw3
DNYDykEpQQd/3ZfBhRQU7PkCwMyTfJtEA0fCWXzRCPb0Vm1qo+/agGRTwU7pkrJz
t9JOx0wcZZhwPpJP2I3vt13kk3FWB0KRTS97lkwzvnqdL7qj+REJZVDeVlyOn9SL
Ak8JZBa03Ha5ycOgXcv0fMmT6TRlKnsYlMySakEbIEYM3ZzfsVHmcazBWoKmwhT2
M0ekpaj5UTym4vofEixI4OahMVbI+b/vIjCY/bigJLirzf59+UrMWdIzZa0Fc3oo
5VBEp1p2vaKqsWS2QAUGBLHJT4Phk8LNmRZZkfxC3ydcDdz08lU6iyTJ2MPyfhiY
qe6JxEpXa3wS7M2vJx1S2RyqXLU4Y8p79EUACufe1GrDHSUVttvFWLV50bVb67YE
uAH/glvEeObMo7Ro9e1SzcyOpN9GylqLl9/uhzFAXXtq7VZHha9OMY0J
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
MIIF+TCCA+GgAwIBAgIQP5pOVyFOsPlqVdxhNyFtQzANBgkqhkiG9w0BAQsFADB5
MQswCQYDVQQGEwJVUzESMBAGA1UEBxMJQ2hhcmxvdHRlMRMwEQYDVQQKEwpOZXRG
b3VuZHJ5MRAwDgYDVQQLEwdBRFYtREVWMS8wLQYDVQQDEyZWTS0wLTE0LXVidW50
dS1zaWduaW5nLXJvb3QtY2EgUm9vdCBDQTAeFw0yNjA1MDcwNzE4NDFaFw0zNjA1
MDQwNzE5NDBaMIGPMQswCQYDVQQGEwJVUzESMBAGA1UEBxMJQ2hhcmxvdHRlMRMw
EQYDVQQKEwpOZXRGb3VuZHJ5MRAwDgYDVQQLEwdBRFYtREVWMUUwQwYDVQQDDDxW
TS0wLTE0LXVidW50dS1zaWduaW5nLWludGVybWVkaWF0ZV9ncmFuZHBhcmVudF9p
bnRlcm1lZGlhdGUwggIiMA0GCSqGSIb3DQEBAQUAA4ICDwAwggIKAoICAQCqTxvx
+pCYV1oDHFJ6bHico98xW/127EisCBF5C3nfJRQAwX9cd2dBar59rIeGNFsP5gE0
ynqJLuom3+2Es2fmQCBTxKFPoMqj8r8Fo2fVrwkdOr2fJGm2DS3FqGZ4Xpc3SD2F
7H20otaGv9ugjgBs3B3hYIcr8KhegReihKwikWXpet0C99B870mOCKRjN0SlCfW3
4YMc9lw3FaJTimkqvmPdBXxlTfMp2ajeJ0etNLOKMbJt4/Lk20Wn8gCQQ/7ztg3+
vUZro+2e8VbhxxzO9rk9zl7wy185tJ2e4UzkYaQF7RQAip+1gxQ6RQmQ8JIUJ/C7
Z4UddPxloWv4TXstLNyd6qKJHBz43KhlqSzlW1w3eFoTvbR2vYlVi/4RoOa0zrQS
9Kt04bau2xhzKLgLZXGlGj3vjegK1elfzuCqSFNjoKb476cigryO4Ujwzw9zLjE5
rp2XiNyw6ZFbou2D5YvZ0tdEHBRxOC5v30zPOouDnIVAN7xKFbr7xF1vOrxY4leq
e0w+aAe+a3h3jziNmnccm+tdQGhsXf9Q31VhM+bqvwmzm0DjC1rPLzTOYO8p0cvr
Lhb639lhVD2RWF0wQDmBEFoJiv4BHSfHNbdowt4EJm/nrqloXZMEyto/yNIxYmN4
+WtFxYfrp2XftcVF7iwUZ4U7YlEP3UloUGWSBQIDAQABo2YwZDAOBgNVHQ8BAf8E
BAMCAYYwEgYDVR0TAQH/BAgwBgEB/wIBAjAdBgNVHQ4EFgQUEO662Ph8AV3tHGAQ
cnvr14zoFU4wHwYDVR0jBBgwFoAU2nehsxC82rYAo7gBUP8nAzhxkL0wDQYJKoZI
hvcNAQELBQADggIBAKomtk2LiH4qb6H17QBeoRppEC28PQMNgbYNitEbRhD4QHOU
tDC/N9OYklVPmKgOTpcATvKv9kYq9QuH5p3IIX6gyuQ5cohxASUc7h6y3aVUjthc
0FzL+dW2EzQhrHd9NFOr5yZ5qjqvefMcyK43pBHVFIBkyMIB40xu6uMG1mDoS31A
gmrvvO1D6jpxfxzmldl0VnizEsRGSeuC+EWgh6tOjStxJyMtlZiBH2PkLnEEWjkk
xd9A4rj/c6SE0Tr3PyCUU6dDP7TtBXOF2Yf+1592I2YrzZRQHm+3Z89H+mGDXviG
Wrn0YC5Ny6YilhaH6F9Q7g26a06mxqbq+IpiZ64mYf3+s1TXPCpkTVV3gTFvoxpB
fdHxOuL07LANdhunzWAyuQxwE8mEGw13tIAxrrBXDc1c4DVrjFtjmuQiF574gUrf
kw1K7uATH7tEn98Hx2aGCJBdACor3bl0MG/P/8c8arQoXqFHckmq4cu/lcSCu/eV
sQw+PSak42I5KP4dTW4jhJPfufKheWcCW7yGmobMzWufUjcw1KOwjEivs6bycyYT
7sOByE8Q7olQQGNnCa45B94w3C2vwCeu9Sq+uDomiKLs+C7bxaACaEIyCVrH2E8V
Qp6vB0QJoRjEHQdBoHmOuGI61bSIzK1tXzZq/HirtYszp+8VZFkVyNwC+nzk
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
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
SQ==
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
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
lElqROxaq48J+xv7lQOJx67geA==
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
MIIF8TCCA9mgAwIBAgIRAI+MYhC9NEt/BY0TK6uqpZkwDQYJKoZIhvcNAQELBQAw
gYExCzAJBgNVBAYTAlVTMRIwEAYDVQQHEwlDaGFybG90dGUxEzARBgNVBAoTCk5l
dEZvdW5kcnkxEDAOBgNVBAsTB0FEVi1ERVYxNzA1BgNVBAMTLlZNLTAtMTQtdWJ1
bnR1LWVkZ2UtY29udHJvbGxlci1yb290LWNhIFJvb3QgQ0EwHhcNMjYwNTA3MDcx
ODQwWhcNMzYwNTA0MDcxOTQwWjB+MQswCQYDVQQGEwJVUzESMBAGA1UEBxMJQ2hh
cmxvdHRlMRMwEQYDVQQKEwpOZXRGb3VuZHJ5MRAwDgYDVQQLEwdBRFYtREVWMTQw
MgYDVQQDEytWTS0wLTE0LXVidW50dS1lZGdlLWNvbnRyb2xsZXItaW50ZXJtZWRp
YXRlMIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEAt5w5aLHAW9RtwveZ
BFq4tudzkA3MPduDtGqp61CJtJuB0tKdKLEyGHjFMMxeQnkR4X6Gflndo9OHPwnI
x7c6Byg/Lm+rLjeatmdiSsPmIagvaYMqZydbV5kFQIUmGObnXr/C6kuVqOKYF/wW
rXZIfE4IkUINCFPYXUq18wQa1EitrBV1BgpLMDeTBq2q3b/nNyRCgfroS+TDDZZn
pGWmdGou2qRe2wqv4NxPSUTFOUqTyZ4zLHeDyb4l3UXCeZLOqTaSlfxZxl5hSo0U
V96jLsG6z9PruTTuitTgA+ei/4c5xPB2PpLBd/9HC7Vl4wXwtxl+UZc3GEPWchaP
wA7x2UatM3hAKuYBkrBrGuOMigWNtTI207dE7Miudkluye7KuRLEYMMAb5b0x0UB
WoufiwasFhyYWzOm09SBO0VZFdrVSQ8ppViUNLgdSkRz7zqPuMPPxZqVVKXnSLea
icrJR+lsYXosi1+TdBp4YcLIMrd+foVVcj7HG1dHXKQVh8jDCmVH8Ym3rAhf9xtR
W2gVohT2DwS4Vuw32tLhUXPgwIRC5pcvvKq9CKUdedMjJkFiOtDo8P+frWMkuAwB
XCDfD6ru6/VbiIP15UyxmRFR8AMfZLUqkqzNbVKHCCN778eoLxHErk2ITICwAzQg
IpA1i9S7E0Tfru77e7d4V6LJzd0CAwEAAaNmMGQwDgYDVR0PAQH/BAQDAgGGMBIG
A1UdEwEB/wQIMAYBAf8CAQEwHQYDVR0OBBYEFNKj4vmrD0HN54IaXRMugmty7C8U
MB8GA1UdIwQYMBaAFLpbAX0CLJIUqX6HpkZtmvhzNC7eMA0GCSqGSIb3DQEBCwUA
A4ICAQCc4ge6G8iPUkcUox6FxnSDzaWsF+dKTJ5pdfJOV18WP2MkfYNooWHQEv30
c6nJ9Avzm8YUTy6fwrtx+odlBjRsQOc92TJzVcs2E28Zpu1vK1RlPlbulGwPv6ZQ
6zNodX1CTWb12+/zDAaAquYgI42BAmjXBKBsO7pUxakZEKUaPuPNgo4lxSEMyLCQ
TJgbInvsMc8v4Ku/mzl0u4/RukQjvYX/wkSVLAMK/Kv6DIHe7YQw2Hp/UGapMTnu
Fj1/7BpGUNXfeYZ9iqtZI2zhb6JB1xbyzEKJ4iQWsV0iH/o+Bp/D1D36CregZXbD
qDbtQDlGlj9kwDGKEQUNBOVR0KZfo8tm+j90FvpFk+/frvMhcfQFNUw9uZcdY3Sw
y/WdsFW/eJIK7BV2JVngd8eeeJb70u4lLE/PGKBLiH6JJ9yafojofLH1+LfNDAxP
eui0zkk/8MQsmG05I3/ggmN6uNUryxkbrhFgyzE29p7j8F2IQSDT8N3N4rKdY/gn
aazUgF9D0DUXiDEL90ymbbkzcKf3PqmNoHxpRpiZwb05qLB5kuXhesMqHGuTtD9H
xFwdw81ZRX7haLgDZPY2sQ/ZdfEVGb6uG0KH0TYBQmut7IFkz7mR5zjYe0VejxNL
nesba2rvguO0TbGKjsxbJUyoAEw3xjC+EqdY1zonBkwhEx2FwQ==
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
MIIF8TCCA9mgAwIBAgIQPVMCfzBmCy5ve4iaqc5GRjANBgkqhkiG9w0BAQsFADCB
gTELMAkGA1UEBhMCVVMxEjAQBgNVBAcTCUNoYXJsb3R0ZTETMBEGA1UEChMKTmV0
Rm91bmRyeTEQMA4GA1UECxMHQURWLURFVjE3MDUGA1UEAxMuVk0tMC0xNC11YnVu
dHUtZWRnZS1jb250cm9sbGVyLXJvb3QtY2EgUm9vdCBDQTAeFw0yNjA1MDcwNzE4
MzhaFw0zNjA1MDQwNzE5MzhaMIGBMQswCQYDVQQGEwJVUzESMBAGA1UEBxMJQ2hh
cmxvdHRlMRMwEQYDVQQKEwpOZXRGb3VuZHJ5MRAwDgYDVQQLEwdBRFYtREVWMTcw
NQYDVQQDEy5WTS0wLTE0LXVidW50dS1lZGdlLWNvbnRyb2xsZXItcm9vdC1jYSBS
b290IENBMIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEAu6xzrJb/tuBZ
ClWolJqfVe55ZixeFI+NmPk5JLqJjC2KijBDAlAbtZ8h/X5VdIWuIWlYut8jAWFq
sRfNAGJ0JUZu4TXyAYTTmu9idPkHE+7lFyc/EZVFKZlM62/9Lyx9J4ZQb9GY8knW
joUoWVwbyoQoy7Um/4i4PtXEN3nFNI4j1VWOA6h48zkxh89LqvTz87ac4JdwClls
vpbppu60wXeXt9o6/kvfg8/o7lZHYSEmdMBoQSXxwRplA0Osvr+Qzkv/3Mf28PlZ
kOBpXIwnKxrXCWpePrjgHOQU3v5T9t5N04YgeaVmlxtN0oXOSvyyKoM61OxkiLp3
8Q5eopDTCqfhBzBLs8npcI76hu1rfc8BAZkBk9V/c8jrPO4ugWVTim+XilsvGwPV
eqNDGsMWykuc+E+ZPTV0+pvQdSsqvTYaY6Gu6nu3mqyK+i3bIXoYigEO6emABnGZ
tiEcpwtOBdeldZl4cqQBcrPTd0EObcK6skOdkI0nkb9dM53kTZ+KDHqHPgKfCRsq
XY4srTPaRXKG2UFkdBfkvAYStL7s0nA34rW446hS3ife0MbPNX4Of16jVIc/3JpU
uLkgNjDzEX8TuH+vSjj0EF7jTWW0JZT+wVPbKZBOK3lRY+oTmsF6+2mFZ7Dtv4+R
vR+68wqptnM6dx/B5xa/bDT2bFCa0fMCAwEAAaNjMGEwDgYDVR0PAQH/BAQDAgGG
MA8GA1UdEwEB/wQFMAMBAf8wHQYDVR0OBBYEFLpbAX0CLJIUqX6HpkZtmvhzNC7e
MB8GA1UdIwQYMBaAFLpbAX0CLJIUqX6HpkZtmvhzNC7eMA0GCSqGSIb3DQEBCwUA
A4ICAQC5EtttWW1IvboxcoFZi4dLHfp/Q0cHFOVyMKTZu4bNSCaSdlQjaSwI0+b8
IQR0kxRrvaYtDH2dZIjJnGYrLBiqUfxyenwJy0nFTcltnePEQZuzTtfqq83kLyIA
dUdetn6ixpALqRMzXS376F0H0ApT4hj1j+/CPOsnNeZ732qyvt63NyfBYI8s/YwX
4OqSRojbv0oOgUBmj6luL9H10+1dvgIleHEAXIPriGmaY3vFpWdbKuwAPblh+PLc
ENx10xXzFnh44ebCwfR8CAdEH4tlpNl3CFNzSn/ymfc8w+hpEDO7LNV48Zj07lpO
zxy+qOu/pc50Goo/DPkunH/j58f0zD6BNb3WtYlXGCby59pMN+EqOF2E/ef9Fw1T
3vtVUcYb2CtLH6tYZW5SjOEXEquxLL/JCWDpZ3uThsS4/4fWxT99eqiSWO/9ksGk
4WTjyukqHTX7Z/gzNmYsAkeNWx+R4AHezu4BK9YxEk61TxhiwXPi7iT5TxGKGOWy
oCrX3qVoNsCLOpElt1q/WcAPE2njsjRwPMnB+d09CjMypdBP0tL1t8d0NdZF+m31
RTsvJpDLGmxrtpxh1w16bf2iV7cdL/Hca2sChI7hwTe46kon68UXIuCeevO0dXFH
y0tDgsCF4RmJcRqVeIB1mdhF3CYxzmsF9ImSA4RS24wfXxv2hw==
-----END CERTIFICATE-----
""".trimIndent()

    fun resolveRuntimeConfig(payload: OpenZitiPairingPayload): OpenZitiRuntimeConfig {
        Timber.i("Ziti resolveRuntimeConfig: method=${payload.bootstrap_method} has_jwt=${!payload.enrollment_jwt.isNullOrBlank()} has_identity=${!payload.identity_json_b64.isNullOrBlank()}")
        val identity = when {
            !payload.identity_json_b64.isNullOrBlank() -> {
                Timber.i("Ziti: using pre-enrolled identity JSON")
                RuntimeIdentity(
                    data = String(Base64.decode(payload.identity_json_b64, Base64.DEFAULT), Charsets.UTF_8),
                    format = IDENTITY_FORMAT_JSON,
                )
            }

            !payload.enrollment_jwt.isNullOrBlank() -> {
                Timber.i("Ziti: enrolling identity via JWT")
                enrollIdentity(payload.enrollment_jwt)
            }
            else -> throw IllegalArgumentException("OpenZiti pairing payload is missing bootstrap material")
        }

        return OpenZitiRuntimeConfig(
            serviceName = payload.service_name,
            interceptUrl = payload.intercept_url,
            bootstrapMethod = payload.bootstrap_method,
            identityData = identity.data,
            identityFormat = identity.format,
        )
    }

    fun apply(builder: OkHttpClient.Builder, config: OpenZitiRuntimeConfig): OkHttpClient.Builder {
        ensureReady(config)
        val transportBuilder = builder
            .socketFactory(Ziti.getSocketFactory())
            .dns(object : Dns {
                override fun lookup(hostname: String): List<java.net.InetAddress> {
                    val zitiAddress = Ziti.getDNSResolver().resolve(hostname)
                    return if (zitiAddress != null) {
                        listOf(zitiAddress)
                    } else {
                        java.net.InetAddress.getAllByName(hostname).toList()
                    }
                }
            })

        if (isHttpsIntercept(config.interceptUrl)) {
            val trustManager = buildTrustManager()
            transportBuilder.sslSocketFactory(Ziti.getSSLSocketFactory(), trustManager)
            Timber.i("OpenZiti HTTPS intercept enabled for ${config.interceptUrl}")
        }

        return transportBuilder
    }

    private fun ensureReady(config: OpenZitiRuntimeConfig) {
        val fingerprint = listOf(
            config.serviceName,
            config.interceptUrl,
            config.identityFormat,
            config.identityData,
        )
            .joinToString("|")
            .hashCode()
            .toString()

        synchronized(lock) {
            if (activeContext != null && activeFingerprint == fingerprint) {
                return
            }

            activeContext?.destroy()
            activeContext = null
            activeFingerprint = ""

            // Write identity to temp file to avoid the SDK's 16KB readNBytes buffer limit
            // on the InputStream path (see UtilKt.loadKeystore in ziti-sdk-jvm).
            val tmp = java.io.File.createTempFile("ziti-id-", ".json")
            val context = try {
                tmp.writeBytes(openIdentityBytes(config))
                Ziti.newContext(tmp, EMPTY_PASSWORD)
            } finally {
                tmp.delete()
            }
            try {
                waitForActive(context)
            } catch (error: Throwable) {
                context.destroy()
                throw error
            }

            Timber.i("OpenZiti transport ready for ${config.interceptUrl}")
            activeContext = context
            activeFingerprint = fingerprint
        }
    }

    private fun waitForActive(context: ZitiContext) {
        val deadlineNanos = System.nanoTime() + TimeUnit.SECONDS.toNanos(10)
        while (System.nanoTime() < deadlineNanos) {
            when (val status = context.getStatus()) {
                ZitiContext.Status.Loading -> TimeUnit.MILLISECONDS.sleep(200)
                ZitiContext.Status.Active -> return
                ZitiContext.Status.Disabled -> {
                    throw IllegalStateException("OpenZiti identity is disabled")
                }

                is ZitiContext.Status.NotAuthorized -> {
                    throw IllegalStateException("Failed to activate OpenZiti identity", status.ex)
                }

                is ZitiContext.Status.Unavailable -> {
                    throw IllegalStateException("OpenZiti controller is unavailable", status.ex)
                }

                is ZitiContext.Status.Impaired -> {
                    throw IllegalStateException("OpenZiti identity is impaired", status.ex)
                }

                is ZitiContext.Status.NeedsAuth -> {
                    throw IllegalStateException("OpenZiti identity requires MFA from ${status.provider}")
                }

                else -> TimeUnit.MILLISECONDS.sleep(200)
            }
        }
        throw IllegalStateException("OpenZiti identity did not become active in time")
    }

    private fun openIdentityBytes(config: OpenZitiRuntimeConfig): ByteArray {
        return when (config.identityFormat.lowercase()) {
            IDENTITY_FORMAT_JSON -> config.identityData.toByteArray(Charsets.UTF_8)
            IDENTITY_FORMAT_PKCS12_BASE64 -> Base64.decode(config.identityData, Base64.DEFAULT)
            else -> throw IllegalArgumentException("Unsupported OpenZiti identity format: ${config.identityFormat}")
        }
    }

    private fun enrollIdentity(jwt: String): RuntimeIdentity {
        Timber.i("Ziti enrollIdentity: starting manual enrollment")

        // Parse JWT to extract controller URL and enrollment token (jti = UUID token)
        val parts = jwt.split(".")
        require(parts.size == 3) { "Invalid JWT format" }
        val payloadJson = JSONObject(
            String(Base64.decode(parts[1], Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP), Charsets.UTF_8)
        )
        val controllerUrl = payloadJson.optString("iss", "").trimEnd('/')
        val enrollmentToken = payloadJson.optString("jti", "")
        require(controllerUrl.isNotBlank()) { "JWT missing issuer (iss)" }
        require(enrollmentToken.isNotBlank()) { "JWT missing token (jti)" }
        Timber.i("Ziti enrollIdentity: controller=$controllerUrl token=$enrollmentToken")

        // Generate EC key pair (P-256)
        val keyPairGen = java.security.KeyPairGenerator.getInstance("EC")
        keyPairGen.initialize(java.security.spec.ECGenParameterSpec("secp256r1"))
        val keyPair = keyPairGen.generateKeyPair()

        // Build CSR using BouncyCastle (available as transitive dep of ziti SDK)
        val csrBuilder = org.bouncycastle.pkcs.PKCS10CertificationRequestBuilder(
            org.bouncycastle.asn1.x500.X500Name("CN=xianyu-mobile"),
            org.bouncycastle.asn1.x509.SubjectPublicKeyInfo.getInstance(keyPair.public.encoded)
        )
        val signer = org.bouncycastle.operator.jcajce.JcaContentSignerBuilder("SHA256withECDSA")
            .build(keyPair.private)
        val csrObj = csrBuilder.build(signer)
        val csrPem = pemEncode(csrObj.encoded, "CERTIFICATE REQUEST")

        // Send enrollment request following OpenZiti OTT protocol:
        // POST raw PEM CSR to /edge/client/v1/enroll?method=ott&token=<jti>
        // with Content-Type: application/x-pem-file
        val caCerts = loadCACerts()
        val enrollmentUrl = "$controllerUrl/edge/client/v1/enroll?method=ott&token=$enrollmentToken"
        Timber.i("Ziti enrollIdentity: POST $enrollmentUrl (raw PEM)")
        val certPem: String
        try {
            val sslContext = javax.net.ssl.SSLContext.getInstance("TLS")
            val tmf = javax.net.ssl.TrustManagerFactory.getInstance(
                javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm()
            )
            val caKS = java.security.KeyStore.getInstance(java.security.KeyStore.getDefaultType())
            caKS.load(null, null)
            caCerts.forEachIndexed { idx, c -> caKS.setCertificateEntry("ca-$idx", c) }
            tmf.init(caKS)
            sslContext.init(null, tmf.trustManagers, null)

            val conn = java.net.URL(enrollmentUrl).openConnection() as javax.net.ssl.HttpsURLConnection
            conn.sslSocketFactory = sslContext.socketFactory
            conn.requestMethod = "POST"
            conn.setRequestProperty("Content-Type", "application/x-pem-file")
            conn.doOutput = true

            // Body is raw PEM bytes, NOT JSON
            conn.outputStream.use { it.write(csrPem.toByteArray(Charsets.UTF_8)) }

            val code = conn.responseCode
            if (code != 200) {
                val err = conn.errorStream?.bufferedReader()?.readText() ?: "unknown"
                throw IllegalStateException("Enrollment HTTP $code: $err")
            }

            // Response may be JSON {"data":{"cert":"pem..."}} or raw PEM
            val respBody = conn.inputStream.bufferedReader().readText().trim()
            val contentType = conn.contentType ?: ""
            certPem = if (contentType.contains("application/json")) {
                JSONObject(respBody).getJSONObject("data").getString("cert")
            } else {
                respBody
            }
        } catch (e: Exception) {
            Timber.e(e, "Ziti enrollIdentity: enrollment FAILED")
            throw IllegalStateException("OpenZiti 注册失败: ${e.message}", e)
        }

        // Build identity JSON with private key, signed cert, and full CA chain
        val keyPem = "pem:" + pemEncode(keyPair.private.encoded, "PRIVATE KEY")
        val certPemWithPrefix = "pem:$certPem"

        val identityJson = JSONObject().apply {
            put("ztAPI", "$controllerUrl/edge/client/v1")
            put("id", JSONObject().apply {
                put("key", keyPem)
                put("cert", certPemWithPrefix)
                put("ca", "pem:$CONTROLLER_CA_CHAIN_PEM")
            })
        }

        Timber.i("Ziti enrollIdentity: enrolled, built identity JSON with CA chain")
        return RuntimeIdentity(
            data = identityJson.toString(),
            format = IDENTITY_FORMAT_JSON,
        )
    }

    private fun pemEncode(encoded: ByteArray, label: String): String {
        val b64 = Base64.encodeToString(encoded, Base64.NO_WRAP)
        val lines = b64.chunked(64)
        return "-----BEGIN $label-----\n${lines.joinToString("\n")}\n-----END $label-----\n"
    }

    private fun loadCACerts(): List<X509Certificate> {
        return try {
            val cf = CertificateFactory.getInstance("X.509")
            cf.generateCertificates(ByteArrayInputStream(CONTROLLER_CA_CHAIN_PEM.toByteArray(Charsets.UTF_8)))
                .filterIsInstance<X509Certificate>()
        } catch (e: Exception) {
            Timber.e(e, "Ziti: failed to load hardcoded CA certs")
            emptyList()
        }
    }

    private fun buildTrustManager(): X509TrustManager {
        val trustManagerFactory = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm())
        trustManagerFactory.init(null as KeyStore?)
        return trustManagerFactory.trustManagers
            .filterIsInstance<X509TrustManager>()
            .first()
    }

    private fun isHttpsIntercept(url: String): Boolean {
        return runCatching { URI(url).scheme.equals("https", ignoreCase = true) }
            .getOrDefault(false)
    }

    private data class RuntimeIdentity(
        val data: String,
        val format: String,
    )
}
