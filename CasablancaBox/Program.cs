using System.Diagnostics;
using System.Globalization;
using Mars.Common.Core.Logging;
using Mars.Components.Starter;
using Mars.Core.Simulation;
using Mars.Interfaces;
using Mars.Interfaces.Model;
using Mars.Interfaces.Model.Options;
using SOHModel;

namespace CasablancaBox;

internal static class Program
{
    private static void Main(string[] args)
    {
        var watch = Stopwatch.StartNew();
        Thread.CurrentThread.CurrentCulture = new CultureInfo("EN-US");
        LoggerFactory.SetLogLevel(LogLevel.Off);

        var description = Startup.CreateModelDescription();

        var (application, outputPath) = BuildApplication(description, args);

        CleanStaleTripOutputs(outputPath);

        var simulation = application.Resolve<ISimulation>();
        simulation.StartSimulation();
        MoveTripOutputs(outputPath);
        watch.Stop();
        Console.WriteLine($"Complete execution lasted:           {watch.ElapsedMilliseconds} ms");
    }

    private static (ISimulationContainer Application, string? OutputPath) BuildApplication(
        ModelDescription description, string[] args)
    {
        string? configArg = null;
        string? outputDirOverride = null;

        for (var i = 0; i < args.Length; i++)
        {
            if (args[i].Equals("--output-dir", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Length)
            {
                outputDirOverride = args[++i];
            }
            else if (configArg == null && args[i].EndsWith(".json", StringComparison.OrdinalIgnoreCase))
            {
                configArg = args[i];
            }
        }

        if (configArg != null)
        {
            var config = LoadConfigFromFile(configArg, outputDirOverride);
            return (SimulationStarter.BuildApplication(description, config), config.Globals?.CsvOptions?.OutputPath);
        }

        if (args is { Length: > 0 } && outputDirOverride == null)
            return (SimulationStarter.BuildApplication(description, args), null);

        var defaultConfig = GetDefaultConfig(outputDirOverride);
        return (SimulationStarter.BuildApplication(description, defaultConfig),
            defaultConfig.Globals?.CsvOptions?.OutputPath);
    }

    private static readonly string[] KnownTripOutputFiles =
    {
        "Citizen_trips.geojson",
        "BusDriver_trips.geojson",
        "TramDriver_trips.geojson",
        "TrainDriver_trips.geojson"
    };

    private static void CleanStaleTripOutputs(string? outputPath)
    {
        if (string.IsNullOrWhiteSpace(outputPath)) return;
        foreach (var file in KnownTripOutputFiles)
        {
            if (File.Exists(file)) File.Delete(file);
            var target = Path.Combine(outputPath, file);
            if (File.Exists(target)) File.Delete(target);
        }
    }

    private static void MoveTripOutputs(string? outputPath)
    {
        if (string.IsNullOrWhiteSpace(outputPath)) return;
        Directory.CreateDirectory(outputPath);
        foreach (var file in KnownTripOutputFiles)
        {
            if (!File.Exists(file)) continue;
            var destination = Path.Combine(outputPath, file);
            File.Move(file, destination, overwrite: true);
        }
    }

    private static SimulationConfig LoadConfigFromFile(string path, string? outputDirOverride = null)
    {
        if (!File.Exists(path))
            throw new FileNotFoundException($"Simulation configuration file not found: {path}", path);

        var config = SimulationConfig.Deserialize(File.ReadAllText(path));
        ApplyOutputOverrideAndEnsureDir(config, outputDirOverride);
        return config;
    }

    private static SimulationConfig GetDefaultConfig(string? outputDirOverride = null)
    {
        var configValue = Environment.GetEnvironmentVariable("CONFIG");
        SimulationConfig simulationConfig;

        if (!string.IsNullOrWhiteSpace(configValue))
        {
            Console.WriteLine("Use passed simulation config by environment variable");
            simulationConfig = File.Exists(configValue)
                ? SimulationConfig.Deserialize(File.ReadAllText(configValue))
                : SimulationConfig.Deserialize(configValue);
        }
        else
        {
            simulationConfig = SimulationConfig.Deserialize(File.ReadAllText("scenarios/config_baseline.json"));
        }

        ApplyOutputOverrideAndEnsureDir(simulationConfig, outputDirOverride);
        return simulationConfig;
    }

    private static void ApplyOutputOverrideAndEnsureDir(SimulationConfig config, string? outputDirOverride)
    {
        if (config.Globals == null) return;

        // Avoid MARS Console.CursorTop crash when stdout is redirected (scripts/CI).
        if (Console.IsOutputRedirected)
            config.Globals.ShowConsoleProgress = false;

        if (!string.IsNullOrWhiteSpace(outputDirOverride))
        {
            config.Globals.CsvOptions ??= new CsvOptions();
            config.Globals.CsvOptions.OutputPath = outputDirOverride;
        }

        var outputPath = config.Globals.CsvOptions?.OutputPath;
        if (!string.IsNullOrWhiteSpace(outputPath))
            Directory.CreateDirectory(outputPath);
    }
}
