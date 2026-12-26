using System;
using System.Collections.Generic;
using System.Linq;
using Mars.Components.Environments;
using Mars.Interfaces.Environments;
using Moq;
using SOHModel.Domain.Graph;
using SOHModel.Multimodal.Model;
using SOHModel.Multimodal.Multimodal;
using SOHModel.Multimodal.Routing;
using SOHModel.Train.Station;
using SOHModel.Tram.Station;
using Xunit;

namespace SOHTests.MultimodalModelTests.RoutingTests;

public class TransitExpectedTravelTimeTests
{
    private static Route CreateStraightRoute(double lengthMeters, SpatialModalityType modality)
    {
        var env = new SpatialGraphEnvironment();
        var a = env.AddNode(0, 0);
        var b = env.AddNode(0.05, 0);
        env.AddEdge(a, b, lengthMeters,
            new Dictionary<string, object> { { "length", lengthMeters }, { "maxspeed", 50 } },
            modality);
        return env.FindShortestRoute(a, b, e => e.Modalities.Contains(modality));
    }

    [Fact]
    public void ExpectedTravelTime_AccountsForBusInVehicleAndBoardingTime()
    {
        var route = new MultimodalRoute();
        route.Add(CreateStraightRoute(3600, SpatialModalityType.CarDriving), ModalChoice.Bus);

        var seconds = route.ExpectedTravelTime();
        // 3600m at 18 km/h (5 m/s) = 720s + 180s boarding wait = 900s
        Assert.InRange(seconds, 850, 950);
    }

    [Fact]
    public void ExpectedTravelTime_AppliesRentalBikeDockingOverheadAndUrbanSpeed()
    {
        var ownBike = new MultimodalRoute();
        ownBike.Add(CreateStraightRoute(3000, SpatialModalityType.Cycling), ModalChoice.CyclingOwnBike);

        var rentalBike = new MultimodalRoute();
        rentalBike.Add(CreateStraightRoute(3000, SpatialModalityType.Cycling), ModalChoice.CyclingRentalBike);

        var ownSec = ownBike.ExpectedTravelTime();
        var rentalSec = rentalBike.ExpectedTravelTime();
        // Own bike: 3000m / (20/3.6) = 540s; Rental bike: 3000m / (15/3.6) + 60s = 780s
        Assert.InRange(ownSec, 530, 550);
        Assert.InRange(rentalSec, 760, 800);
        Assert.True(rentalSec > ownSec);
    }

    [Fact]
    public void Citizen_CapabilityCyclingWithProbability_RespectsBoundsAndRate()
    {
        var never = new Citizen { CapabilityCyclingWithProbability = 0.0 };
        Assert.False(never.CapabilityCycling);

        var always = new Citizen { CapabilityCyclingWithProbability = 1.0 };
        Assert.True(always.CapabilityCycling);

        var enabled = 0;
        for (var i = 0; i < 400; i++)
        {
            var c = new Citizen { CapabilityCyclingWithProbability = 0.25 };
            if (c.CapabilityCycling) enabled++;
        }
        Assert.InRange(enabled, 60, 140);
    }

    [Fact]
    public void ExpectedTravelTime_DistinguishesFasterHeavyRailFromTramway()
    {
        var tramEnv = new SpatialGraphEnvironment();
        var n1 = tramEnv.AddNode(-7.67, 33.535);
        var n2 = tramEnv.AddNode(-7.62, 33.535);
        tramEnv.AddEdge(n1, n2, 5000, new Dictionary<string, object> { { "length", 5000 } },
            new[] { SpatialModalityType.TrainDriving, SpatialModalityType.Walking });
        tramEnv.AddEdge(n2, n1, 5000, new Dictionary<string, object> { { "length", 5000 } },
            new[] { SpatialModalityType.TrainDriving, SpatialModalityType.Walking });

        var graphLayer = new SpatialGraphMediatorLayer { Environment = tramEnv };

        var tramLayer = CreateTramStationLayerMock(new[]
        {
            CreateTramStation("t1", n1.Position, "T1"),
            CreateTramStation("t2", n2.Position, "T1")
        });
        var trainLayer = CreateTrainStationLayerMock(new[]
        {
            CreateTrainStation("r1", n1.Position, "TNR"),
            CreateTrainStation("r2", n2.Position, "TNR")
        });

        var tramRoute = new WalkingTramDrivingMultimodalRoute(graphLayer, tramLayer, n1.Position, n2.Position);
        var trainRoute = new WalkingTrainDrivingMultimodalRoute(graphLayer, trainLayer, n1.Position, n2.Position);

        var tramSeconds = tramRoute.ExpectedTravelTime();
        var trainSeconds = trainRoute.ExpectedTravelTime();

        // 5000m Tram (20 km/h + 180s = ~1080s) vs Train (50 km/h + 240s = ~600s)
        Assert.True(tramSeconds > 900, $"Expected tram route > 900s, got {tramSeconds}");
        Assert.True(trainSeconds > 400, $"Expected train route > 400s, got {trainSeconds}");
        Assert.True(trainSeconds < tramSeconds, $"Expected heavy rail ({trainSeconds}s) faster than tram ({tramSeconds}s)");

        // ActiveRailKind distinguishes Tram vs Train cleanly
        var mockMultimodalLayer = new Mock<IMultimodalLayer>();
        mockMultimodalLayer.Setup(l => l.Context).Returns(Mars.Interfaces.SimulationContext.Start2020InSeconds);
        var agent = new ProbeCitizen { MultimodalLayer = mockMultimodalLayer.Object };
        agent.SetRouteForTest(tramRoute);
        Assert.Equal("Tram", agent.ActiveRailKind);
        agent.SetRouteForTest(trainRoute);
        Assert.Equal("Train", agent.ActiveRailKind);
        agent.SetRouteForTest(null);
        Assert.Equal("", agent.ActiveRailKind);
    }

    private static TramStation CreateTramStation(string id, Position pos, string lines)
    {
        var st = new TramStation { Position = pos };
        st.Update(new Mars.Interfaces.Data.VectorStructuredData
        {
            Geometry = new NetTopologySuite.Geometries.Point(pos.X, pos.Y),
            Data = new Dictionary<string, object>
            {
                { "id", id },
                { "short_name", id },
                { "lines", lines }
            }
        });
        return st;
    }

    private static TrainStation CreateTrainStation(string id, Position pos, string lines)
    {
        var st = new TrainStation { Position = pos };
        st.Update(new Mars.Interfaces.Data.VectorStructuredData
        {
            Geometry = new NetTopologySuite.Geometries.Point(pos.X, pos.Y),
            Data = new Dictionary<string, object>
            {
                { "id", id },
                { "short_name", id },
                { "lines", lines }
            }
        });
        return st;
    }

    private sealed class ProbeCitizen : MultiCapableAgent<IMultimodalLayer>
    {
        public void SetRouteForTest(MultimodalRoute route) => MultimodalRoute = route;
        public override void Tick() { }
    }

    private static ITramStationLayer CreateTramStationLayerMock(IEnumerable<TramStation> stations)
    {
        var list = stations.ToList();
        var mock = new Mock<ITramStationLayer>();
        mock.Setup(l => l.Nearest(It.IsAny<Position>(), It.IsAny<Func<TramStation, bool>>()))
            .Returns((Position pos, Func<TramStation, bool> pred) =>
                list.Where(s => pred == null || pred(s))
                    .OrderBy(s => s.Position.DistanceInMTo(pos))
                    .FirstOrDefault());
        mock.Setup(l => l.Features).Returns(list.Cast<Mars.Interfaces.Layers.IVectorFeature>().ToList());
        return mock.Object;
    }

    private static ITrainStationLayer CreateTrainStationLayerMock(IEnumerable<TrainStation> stations)
    {
        var list = stations.ToList();
        var mock = new Mock<ITrainStationLayer>();
        mock.Setup(l => l.Nearest(It.IsAny<Position>(), It.IsAny<Func<TrainStation, bool>>()))
            .Returns((Position pos, Func<TrainStation, bool> pred) =>
                list.Where(s => pred == null || pred(s))
                    .OrderBy(s => s.Position.DistanceInMTo(pos))
                    .FirstOrDefault());
        mock.Setup(l => l.Features).Returns(list.Cast<Mars.Interfaces.Layers.IVectorFeature>().ToList());
        return mock.Object;
    }
}
