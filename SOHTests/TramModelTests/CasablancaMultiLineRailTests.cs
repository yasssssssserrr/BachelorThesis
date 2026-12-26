using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading;
using Mars.Components.Environments;
using Mars.Interfaces;
using Mars.Interfaces.Data;
using Mars.Interfaces.Environments;
using Mars.Interfaces.Model;
using Mars.Interfaces.Model.Options;
using SOHModel.Domain.Graph;
using SOHModel.Multimodal.Routing;
using SOHModel.Train.Route;
using SOHModel.Train.Station;
using SOHModel.Tram.Route;
using SOHModel.Tram.Station;
using Xunit;

namespace SOHTests.TramModelTests;

public class CasablancaMultiLineRailTests
{
    private static string ResolveResource(string fileName)
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir != null)
        {
            var candidate = Path.Combine(dir.FullName, "CasablancaBox", "resources", fileName);
            if (File.Exists(candidate)) return candidate;
            dir = dir.Parent;
        }

        throw new FileNotFoundException($"Could not locate CasablancaBox/resources/{fileName}");
    }

    [Fact]
    public void TramT1ToT2TransferAtAbdelmoumen_AndDisjointOncfTnrRail_WorkSimultaneously()
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        var env = new SpatialGraphEnvironment(new SpatialGraphOptions
        {
            GraphImports = new List<Input>
            {
                new()
                {
                    File = ResolveResource("casa_corridor_walk.graphml"),
                    InputConfiguration = new InputConfiguration
                    {
                        IsBiDirectedImport = true,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.Walking }
                    }
                },
                new()
                {
                    File = ResolveResource("casablanca_tram_network.graphml"),
                    InputConfiguration = new InputConfiguration
                    {
                        IsBiDirectedImport = true,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.TrainDriving }
                    }
                },
                new()
                {
                    File = ResolveResource("casablanca_oncf_rail.graphml"),
                    InputConfiguration = new InputConfiguration
                    {
                        IsBiDirectedImport = true,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.TrainDriving }
                    }
                }
            }
        });

        var graphLayer = new SpatialGraphMediatorLayer { Environment = env };

        var tramStations = new TramStationLayer { Context = SimulationContext.Start2020InSeconds };
        tramStations.InitLayer(new LayerInitData
        {
            LayerInitConfig = new LayerMapping { File = ResolveResource("casablanca_tram_stations.geojson") }
        });
        var tramRoutes = TramRouteReader.Read(ResolveResource("tram_lines.csv"), tramStations);
        Assert.True(tramRoutes.ContainsKey("T1") && tramRoutes["T1"].Entries.Count >= 8);
        Assert.True(tramRoutes.ContainsKey("T2") && tramRoutes["T2"].Entries.Count >= 5);

        var trainStations = new TrainStationLayer { Context = SimulationContext.Start2020InSeconds };
        trainStations.InitLayer(new LayerInitData
        {
            LayerInitConfig = new LayerMapping { File = ResolveResource("casablanca_oncf_stations.geojson") }
        });
        var trainRoutes = TrainRouteReader.Read(ResolveResource("train_tnr_line.csv"), trainStations);
        Assert.True(trainRoutes.ContainsKey("TNR") && trainRoutes["TNR"].Entries.Count >= 2);

        // Pick a T1-only southern station (Lissasfa) and a T2-only western/eastern station (Littoral)
        var t1Start = tramRoutes["T1"].Entries.First().From.Position;
        var t2Goal = tramRoutes["T2"].Entries.First().From.Position;
        var inter = tramStations.Features.OfType<TramStation>().Single(s => s.Lines.Contains("T1") && s.Lines.Contains("T2"));
        var nStart = env.NearestNode(t1Start, SpatialModalityType.TrainDriving);
        var nInter = env.NearestNode(inter.Position, SpatialModalityType.TrainDriving);
        var nGoal = env.NearestNode(t2Goal, SpatialModalityType.TrainDriving);
        Assert.NotNull(nStart);
        Assert.NotNull(nInter);
        Assert.NotNull(nGoal);
        var r1 = env.FindShortestRoute(nStart, nInter, e => e.Modalities.Contains(SpatialModalityType.TrainDriving));
        var r2 = env.FindShortestRoute(nInter, nGoal, e => e.Modalities.Contains(SpatialModalityType.TrainDriving));
        Assert.True(r1 is { Count: > 0 }, $"Leg1 null/empty: nStart={nStart.Position} -> nInter={nInter.Position}");
        Assert.True(r2 is { Count: > 0 }, $"Leg2 null/empty: nInter={nInter.Position} -> nGoal={nGoal.Position}");

        var transferRoute = new WalkingTramDrivingMultimodalRoute(graphLayer, tramStations, t1Start, t2Goal);

        var railLegs = transferRoute.Stops.Where(s => s.ModalChoice == ModalChoice.Train).ToList();
        Assert.Equal(2, railLegs.Count); // 2-leg T1 -> Abdelmoumen -> T2 transfer!

        // Verify ONCF TNR routes cleanly between its first and last stations on the disjoint heavy-rail subgraph
        var oncfStart = trainRoutes["TNR"].Entries.First().From.Position;
        var oncfGoal = trainRoutes["TNR"].Entries.Last().To.Position;
        var oncfRoute = new WalkingTrainDrivingMultimodalRoute(graphLayer, trainStations, oncfStart, oncfGoal);
        Assert.Contains(oncfRoute.Stops, s => s.ModalChoice == ModalChoice.Train);
    }
}
