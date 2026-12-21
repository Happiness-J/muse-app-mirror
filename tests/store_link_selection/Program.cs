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
Expect("two bundles of one version stay on that version", Moniker(samePicked)?.Contains("_6.36.100.0_") == true);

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

if (failed)
{
    throw new InvalidOperationException("store selection fixtures failed");
}
