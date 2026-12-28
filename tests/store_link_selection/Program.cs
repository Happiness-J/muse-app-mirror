using System.Reflection;

var assembly = Assembly.LoadFrom(args[0]);
var program = assembly.GetType("Program", throwOnError: true)!;
var candidateType = assembly.GetType("Program+PackageCandidate", throwOnError: true)!;

object Candidate(string moniker, string packageType = "UAP", string updateId = "update", string revision = "1")
{
    return Activator.CreateInstance(candidateType, moniker, packageType, updateId, revision)!;
}

object List(params object[] items)
{
    var typed = Array.CreateInstance(candidateType, items.Length);
    for (var index = 0; index < items.Length; index++)
    {
        typed.SetValue(items[index], index);
    }

    return typed;
}

var selectMain = program.GetMethod("SelectMainPackage", BindingFlags.NonPublic | BindingFlags.Static)!;
var selectDependencies = program.GetMethod("SelectDependencies", BindingFlags.NonPublic | BindingFlags.Static)!;
var tryParse = program.GetMethod("TryParsePackageVersion", BindingFlags.NonPublic | BindingFlags.Static)!;
var parseCandidates = program.GetMethod("ParsePackageCandidates", BindingFlags.NonPublic | BindingFlags.Static)!;

bool Parses(string moniker)
{
    object? version = null;
    var parsed = (bool)tryParse.Invoke(null, new object?[] { moniker, version })!;
    return parsed;
}

string? Moniker(object? candidate)
{
    return candidate?.GetType().GetProperty("PackageMoniker")?.GetValue(candidate) as string;
}

var failed = false;
void Expect(string name, bool condition)
{
    if (!condition)
    {
        Console.Error.WriteLine("FAIL " + name);
        failed = true;
        return;
    }

    Console.WriteLine("OK " + name);
}

Expect("suffix is not a version", !Parses("Facebook.Muse_6.36.100.0-preview_neutral_~_8xx8rvfyw5nnt"));
Expect("short version is not a version", !Parses("Facebook.Muse_6.36_neutral_~_8xx8rvfyw5nnt"));
Expect("five parts are not a version", !Parses("Facebook.Muse_6.36.100.0.1_neutral_~_8xx8rvfyw5nnt"));
Expect("leading zero is not a version", !Parses("Facebook.Muse_06.36.100.0_neutral_~_8xx8rvfyw5nnt"));
Expect("current version parses", Parses("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt"));

var onlyBad = List(Candidate("Facebook.Muse_6.36.100.0-preview_neutral_~_8xx8rvfyw5nnt"));
Expect("only a bad version selects nothing", selectMain.Invoke(null, new object[] { onlyBad, "Facebook.Muse", "neutral" }) is null);

var badBesideCurrent = List(
    Candidate("Facebook.Muse_9.0.0.0-preview_neutral_~_8xx8rvfyw5nnt", updateId: "bad"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt", updateId: "current"));
Expect(
    "a bad version does not replace the current bundle",
    Moniker(selectMain.Invoke(null, new object[] { badBesideCurrent, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt");

var sameVersion = List(
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_zzzzzzzzzzzzz", updateId: "other"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt", updateId: "known"));
var samePicked = selectMain.Invoke(null, new object[] { sameVersion, "Facebook.Muse", "neutral" });
Expect(
    "the known publisher wins when the other bundle is listed first",
    Moniker(samePicked) == "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt");
var reversed = List(
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt", updateId: "known"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_zzzzzzzzzzzzz", updateId: "other"));
Expect(
    "the known publisher still wins when it is listed first",
    Moniker(selectMain.Invoke(null, new object[] { reversed, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt");
var newerOther = List(
    Candidate("Facebook.Muse_6.37.0.0_neutral_~_zzzzzzzzzzzzz", updateId: "newer-other"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt", updateId: "known"));
Expect(
    "a newer bundle still wins over the known publisher",
    Moniker(selectMain.Invoke(null, new object[] { newerOther, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.37.0.0_neutral_~_zzzzzzzzzzzzz");

var nonBundle = List(Candidate("Facebook.Muse_6.37.0.0_x64__8xx8rvfyw5nnt", packageType: "Appx"));
var loose = selectMain.Invoke(null, new object[] { nonBundle, "Facebook.Muse", "neutral" });
Expect("a lone loose package can still be selected for later rejection", loose is not null);
Expect("that package is not a neutral bundle moniker", Moniker(loose)?.Contains("_neutral_~_") != true);

var olderBundle = List(
    Candidate("Facebook.Muse_6.37.0.0_x64__8xx8rvfyw5nnt"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt"));
Expect(
    "neutral probe keeps the bundle instead of a newer loose package",
    Moniker(selectMain.Invoke(null, new object[] { olderBundle, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt");

var resourceOnly = List(Candidate("Facebook.Muse_6.40.0.0_neutral_zh-cn_8xx8rvfyw5nnt"));
Expect(
    "a resource package is not a main package",
    selectMain.Invoke(null, new object[] { resourceOnly, "Facebook.Muse", "neutral" }) is null);

var emptyArchitecture = List(Candidate("Facebook.Muse_6.40.0.0__8xx8rvfyw5nnt"));
Expect(
    "a missing architecture is not a main package",
    selectMain.Invoke(null, new object[] { emptyArchitecture, "Facebook.Muse", "neutral" }) is null);

var resourceBesideBundle = List(
    Candidate("Facebook.Muse_9.0.0.0_neutral_zh-cn_8xx8rvfyw5nnt", updateId: "resource"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt", updateId: "bundle"));
Expect(
    "a resource package does not replace the bundle",
    Moniker(selectMain.Invoke(null, new object[] { resourceBesideBundle, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt");

var x64Request = List(
    Candidate("Facebook.Muse_6.40.0.0_x64__8xx8rvfyw5nnt", updateId: "x64"),
    Candidate("Facebook.Muse_6.36.100.0_neutral_~_8xx8rvfyw5nnt", updateId: "bundle"));
Expect(
    "an x64 request keeps the architecture package",
    Moniker(selectMain.Invoke(null, new object[] { x64Request, "Facebook.Muse", "x64" })) == "Facebook.Muse_6.40.0.0_x64__8xx8rvfyw5nnt");

var tiedArchitecture = List(
    Candidate("Facebook.Muse_6.36.100.0_x64__zzzzzzzzzzzzz", updateId: "other"),
    Candidate("Facebook.Muse_6.36.100.0_x64__8xx8rvfyw5nnt", updateId: "known"));
Expect(
    "the known publisher wins an x64 tie when the other package is listed first",
    Moniker(selectMain.Invoke(null, new object[] { tiedArchitecture, "Facebook.Muse", "x64" })) == "Facebook.Muse_6.36.100.0_x64__8xx8rvfyw5nnt");
var newerOtherArchitecture = List(
    Candidate("Facebook.Muse_6.37.0.0_x64__zzzzzzzzzzzzz", updateId: "newer-other"),
    Candidate("Facebook.Muse_6.36.100.0_x64__8xx8rvfyw5nnt", updateId: "known"));
Expect(
    "a newer x64 package still wins over the known publisher",
    Moniker(selectMain.Invoke(null, new object[] { newerOtherArchitecture, "Facebook.Muse", "x64" })) == "Facebook.Muse_6.37.0.0_x64__zzzzzzzzzzzzz");

var tiedLoose = List(
    Candidate("Facebook.Muse_6.36.100.0_x64__zzzzzzzzzzzzz", updateId: "other-loose"),
    Candidate("Facebook.Muse_6.36.100.0_arm64__8xx8rvfyw5nnt", updateId: "known-loose"));
Expect(
    "a neutral probe with no bundle keeps the known publisher when loose versions tie",
    Moniker(selectMain.Invoke(null, new object[] { tiedLoose, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.36.100.0_arm64__8xx8rvfyw5nnt");


var dependencies = List(
    Candidate("Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe", updateId: "old"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.8.0.0_x64__otherpublisher", updateId: "changed"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.9.0.0-beta_x64__8wekyb3d8bbwe", updateId: "bad"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.9.0.0_arm64__8wekyb3d8bbwe", updateId: "arm"));
var selected = (System.Collections.IEnumerable)selectDependencies.Invoke(null, new object[] { dependencies, "Facebook.Muse", "neutral" })!;
var dependencyMonikers = selected.Cast<object>().Select(Moniker).ToList();
Expect("bad dependency version is dropped", dependencyMonikers.All(item => item?.Contains("-beta") != true));
Expect("changed dependency identity is kept when its version parses", dependencyMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.8.0.0_x64__otherpublisher"));
Expect("older dependency of that identity is not also selected", !dependencyMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.7.2.0_x64__8wekyb3d8bbwe"));
Expect("arm64 dependency stays", dependencyMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.9.0.0_arm64__8wekyb3d8bbwe"));


string Soap(string body)
{
    return "<s:Envelope xmlns:s=\"http://www.w3.org/2003/05/soap-envelope\"><s:Body>" + body + "</s:Body></s:Envelope>";
}

string Fragment(string moniker, string updateId, string revision, string packageType, bool secured)
{
    var metadata = "<AppxMetadata PackageType=\"" + packageType + "\" PackageMoniker=\"" + moniker + "\" />";
    var identity = "<UpdateIdentity UpdateID=\"" + updateId + "\" RevisionNumber=\"" + revision + "\" />";
    var inner = identity + metadata;
    if (secured)
    {
        inner += "<SecuredFragment>kept</SecuredFragment>";
    }

    return inner;
}

System.Collections.IList Parsed(string xml)
{
    return (System.Collections.IList)parseCandidates.Invoke(null, new object[] { xml })!;
}

var encoded = Soap("<Xml>" + System.Net.WebUtility.HtmlEncode(Fragment(
    "Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt",
    "bundle-update",
    "1",
    "UAP",
    true)) + "</Xml>");
var encodedRows = Parsed(encoded);
Expect("encoded sync xml yields the bundle", encodedRows.Count == 1 && Moniker(encodedRows[0]) == "Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt");

var nested = Soap("<Xml>" + Fragment(
    "Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt",
    "nested-update",
    "2",
    "UAP",
    true) + "</Xml>");
Expect("nested elements inside Xml are not a package", Parsed(nested).Count == 0);

var renamed = Soap("<Xml>" + System.Net.WebUtility.HtmlEncode(
    "<UpdateIdentity UpdateID=\"renamed-update\" RevisionNumber=\"3\" />" +
    "<AppxPackageInfo PackageType=\"MsixBundle\" PackageMoniker=\"Facebook.Muse_6.40.0.0_neutral_~_8xx8rvfyw5nnt\" />" +
    "<SecuredFragment>kept</SecuredFragment>") + "</Xml>");
Expect("a renamed metadata element is not a package", Parsed(renamed).Count == 0);

var unsecured = Soap("<Xml>" + System.Net.WebUtility.HtmlEncode(Fragment(
    "Facebook.Muse_6.40.0.0_neutral_~_8xx8rvfyw5nnt",
    "open-update",
    "4",
    "UAP",
    false)) + "</Xml>");
Expect("a fragment without SecuredFragment is not a package", Parsed(unsecured).Count == 0);

var elementFields = Soap("<Xml>" + System.Net.WebUtility.HtmlEncode(
    "<UpdateIdentity><UpdateID>element-update</UpdateID><RevisionNumber>5</RevisionNumber></UpdateIdentity>" +
    "<AppxMetadata><PackageType>UAP</PackageType><PackageMoniker>Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt</PackageMoniker></AppxMetadata>" +
    "<SecuredFragment>kept</SecuredFragment>") + "</Xml>");
var elementRows = Parsed(elementFields);
Expect("element fields still yield the bundle", elementRows.Count == 1 && Moniker(elementRows[0]) == "Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt");

var extraArchitecture = List(
    Candidate("Facebook.Muse_6.40.0.0_x64__8xx8rvfyw5nnt", updateId: "x64"),
    Candidate("Facebook.Muse_6.40.0.0_arm64__8xx8rvfyw5nnt", updateId: "arm"),
    Candidate("Facebook.Muse_6.40.0.0_x86__8xx8rvfyw5nnt", updateId: "x86"),
    Candidate("Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt", updateId: "bundle"));
Expect(
    "neutral still prefers the bundle when x86 appears",
    Moniker(selectMain.Invoke(null, new object[] { extraArchitecture, "Facebook.Muse", "neutral" })) == "Facebook.Muse_6.39.200.0_neutral_~_8xx8rvfyw5nnt");
Expect(
    "arm64 request keeps arm64 and does not take x86",
    Moniker(selectMain.Invoke(null, new object[] { extraArchitecture, "Facebook.Muse", "arm64" })) == "Facebook.Muse_6.40.0.0_arm64__8xx8rvfyw5nnt");

var versionedDependencies = List(
    Candidate("Microsoft.WindowsAppRuntime.2_2.9.0.0_x64__8wekyb3d8bbwe", updateId: "nine"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__8wekyb3d8bbwe", updateId: "ten"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.10.0.0_x86__8wekyb3d8bbwe", updateId: "x86runtime"));
var versionedSelected = (System.Collections.IEnumerable)selectDependencies.Invoke(null, new object[] { versionedDependencies, "Facebook.Muse", "neutral" })!;
var versionedMonikers = versionedSelected.Cast<object>().Select(Moniker).ToList();
Expect("dependency 2.10 stays ahead of 2.9", versionedMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__8wekyb3d8bbwe"));
Expect("dependency 2.9 is not also selected", !versionedMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.9.0.0_x64__8wekyb3d8bbwe"));
Expect("x86 dependency is not selected for neutral", versionedMonikers.All(item => item?.Contains("_x86_") != true));

var tiedRuntime = List(
    Candidate("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__zzzzzzzzzzzzz", updateId: "other"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__8wekyb3d8bbwe", updateId: "microsoft"));
var tiedRuntimeSelected = (System.Collections.IEnumerable)selectDependencies.Invoke(null, new object[] { tiedRuntime, "Facebook.Muse", "neutral" })!;
var tiedRuntimeMonikers = tiedRuntimeSelected.Cast<object>().Select(Moniker).ToList();
Expect(
    "the known runtime publisher wins when the other package is listed first",
    tiedRuntimeMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__8wekyb3d8bbwe")
        && !tiedRuntimeMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__zzzzzzzzzzzzz"));
var newerOtherRuntime = List(
    Candidate("Microsoft.WindowsAppRuntime.2_2.11.0.0_x64__zzzzzzzzzzzzz", updateId: "newer-other"),
    Candidate("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__8wekyb3d8bbwe", updateId: "microsoft"));
var newerOtherSelected = (System.Collections.IEnumerable)selectDependencies.Invoke(null, new object[] { newerOtherRuntime, "Facebook.Muse", "neutral" })!;
var newerOtherMonikers = newerOtherSelected.Cast<object>().Select(Moniker).ToList();
Expect(
    "a newer runtime still wins over the known publisher",
    newerOtherMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.11.0.0_x64__zzzzzzzzzzzzz")
        && !newerOtherMonikers.Contains("Microsoft.WindowsAppRuntime.2_2.10.0.0_x64__8wekyb3d8bbwe"));

if (failed)
{
    throw new InvalidOperationException("store selection fixtures failed");
}

var postSoap = program.GetMethod("PostSoapAsync", BindingFlags.NonPublic | BindingFlags.Static)!;

async Task<string> Post(System.Net.Http.HttpClient client, string url)
{
    var pending = (Task<string>)postSoap.Invoke(null, new object?[] { client, url, "<soap/>" })!;
    return await pending;
}

using var listener = new System.Net.HttpListener();
listener.Prefixes.Add("http://127.0.0.1:8765/");
listener.Start();
var server = Task.Run(async () =>
{
    while (listener.IsListening)
    {
        System.Net.HttpListenerContext context;
        try
        {
            context = await listener.GetContextAsync();
        }
        catch (Exception) when (!listener.IsListening)
        {
            break;
        }

        var path = context.Request.Url?.AbsolutePath ?? "";
        context.Response.StatusCode = 200;
        context.Response.ContentType = "application/soap+xml";
        if (path == "/slow")
        {
            context.Response.SendChunked = true;
            await context.Response.OutputStream.WriteAsync(new byte[] { (byte)'<' });
            await context.Response.OutputStream.FlushAsync();
            await Task.Delay(TimeSpan.FromSeconds(45));
            try
            {
                context.Response.Close();
            }
            catch (Exception)
            {
            }

            continue;
        }

        var body = path switch
        {
            "/bad" => "<not-soap>"u8.ToArray(),
            "/fault" => """<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"><s:Body><s:Fault><s:Code><s:Value>s:Receiver</s:Value></s:Code></s:Fault></s:Body></s:Envelope>"""u8.ToArray(),
            "/huge" => new byte[1024 * 1024 + 1],
            _ => Array.Empty<byte>(),
        };
        if (path == "/huge")
        {
            body[0] = (byte)'<';
        }
        context.Response.ContentLength64 = body.Length;
        if (body.Length > 0)
        {
            await context.Response.OutputStream.WriteAsync(body);
        }

        context.Response.Close();
    }
});

using var http = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(120) };

async Task<bool> Rejects(string url)
{
    try
    {
        await Post(http, url);
        return false;
    }
    catch (Exception)
    {
        return true;
    }
}

Expect("an empty FE3 body is not a successful response", await Rejects("http://127.0.0.1:8765/empty"));
Expect("a malformed FE3 body is not a successful response", await Rejects("http://127.0.0.1:8765/bad"));
Expect("an FE3 SOAP fault is not a successful response", await Rejects("http://127.0.0.1:8765/fault"));
Expect("an FE3 body past 1 MiB is not a successful response", await Rejects("http://127.0.0.1:8765/huge"));
var started = System.Diagnostics.Stopwatch.StartNew();
var slowRejected = await Rejects("http://127.0.0.1:8765/slow");
Expect(
    "a slow FE3 body does not wait for the whole client timeout",
    slowRejected && started.Elapsed < TimeSpan.FromSeconds(45));
listener.Stop();
try
{
    await server;
}
catch (Exception)
{
}

if (failed)
{
    throw new InvalidOperationException("store FE3 response fixtures failed");
}
