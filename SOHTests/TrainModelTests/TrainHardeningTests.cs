using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Mars.Common.Core;
using Mars.Common.IO.Csv;
using Mars.Components.Environments;
using Mars.Core.Data;
using Mars.Interfaces;
using Mars.Interfaces.Environments;
using Mars.Interfaces.Model;
using Mars.Interfaces.Model.Options;
using Moq;
using SOHModel.Bus.Station;
using SOHModel.Domain.Steering.Common;
using SOHModel.Train.Model;
using SOHModel.Train.Station;
using SOHModel.Tram.Station;
using SOHTests.Commons.Agent;
using SOHTests.Commons.Layer;
using Xunit;

namespace SOHTests.TrainModelTests;

public class TrainHardeningTests : IClassFixture<TrainRouteLayerFixture>
{
    private readonly TrainRouteLayerFixture _routeLayerFixture;

    public TrainHardeningTests(TrainRouteLayerFixture routeLayerFixture)
    {
        _routeLayerFixture = routeLayerFixture;
    }

    private TrainLayer CreateLayer()
    {
        return new TrainLayer(_routeLayerFixture.TrainRouteLayer)
        {
            Context = SimulationContext.Start2020InSeconds,
            EntityManager = new EntityManagerImpl(CsvReader.MapData(ResourcesConstants.TrainCsv)),
            GraphEnvironment = new SpatialGraphEnvironment(new SpatialGraphOptions
            {
                GraphImports = new List<Input>
                {
                    new()
                    {
                        File = ResourcesConstants.TrainU1Graph,
                        InputConfiguration = new InputConfiguration
                        {
                            IsBiDirectedImport = true
                        }
                    }
                }
            })
        };
    }

    [Fact]
    public void TrainDriver_ExposesPassengerAmount_AndGuardsZeroMinuteEntryOnReversedRoute()
    {
        var layer = CreateLayer();
        var driver = new TrainDriver(layer, (_, _) => { })
        {
            Line = "U1",
            ReversedRoute = true,
            MinimumBoardingTimeInSeconds = 10
        };

        Assert.Equal(0, driver.PassengerAmount);
        var passenger = new TestPassengerPedestrian();
        Assert.True(driver.Train.TryEnterPassenger(passenger, out _));
        Assert.Equal(1, driver.PassengerAmount);

        // Advance ticks so reversed route finishes without stranding on 0-minute terminal entry
        var startPos = driver.Position;
        for (var tick = 0; tick < 200; tick++, layer.Context.UpdateStep())
            driver.Tick();

        Assert.NotEqual(startPos, driver.Position);
    }

    [Fact]
    public void ParallelBidirectionalTrainDrivers_DoNotRaceOnSharedGraphEnvironment()
    {
        var layer = CreateLayer();
        var drivers = Enumerable.Range(0, 6)
            .Select(i => new TrainDriver(layer, (_, _) => { })
            {
                Line = "U1",
                ReversedRoute = i % 2 == 1,
                MinimumBoardingTimeInSeconds = 5
            })
            .ToList();

        for (var tick = 0; tick < 120; tick++, layer.Context.UpdateStep())
        {
            Parallel.ForEach(drivers, d => d.Tick());
        }

        Assert.All(drivers, d => Assert.NotNull(d.Position));
    }

    [Fact]
    public void Vehicle_ConcurrentEnterNotifyLeave_IsThreadSafe()
    {
        var layer = CreateLayer();
        var driver = new TrainDriver(layer, (_, _) => { }) { Line = "U1" };
        var passengers = Enumerable.Range(0, 40)
            .Select(_ => new Moq.Mock<SOHModel.Domain.Steering.Capables.IPassengerCapable>().Object)
            .ToArray();

        Parallel.For(0, 200, i =>
        {
            var p = passengers[i % passengers.Length];
            driver.Train.TryEnterPassenger(p, out _);
            driver.Train.NotifyPassengers(PassengerMessage.GoalReached);
            driver.Train.LeaveVehicle(p);
        });

        Assert.True(driver.PassengerAmount >= 0);
    }

    [Fact]
    public void Stations_FindWithNullGoal_ReturnsNullWithoutThrowing()
    {
        Assert.Null(new BusStation().Find(null));
        Assert.Null(new TrainStation().Find(null));
        Assert.Null(new TramStation().Find(null));
    }

    [Fact]
    public void WalkingDrivingMultimodalRoute_RerouteHandlesNullCurrentEdgeAndMissingSidewalk()
    {
        var parkingPos = SOHTests.Commons.Environment.FourNodeGraphEnv.Node3Pos;
        var goalPos = SOHTests.Commons.Environment.FourNodeGraphEnv.Node4Pos;

        var envLayer = new Moq.Mock<SOHModel.Domain.Graph.ISpatialGraphLayer>();
        using var parkingFixture = new FourNodeCarParkingLayerFixture(envLayer.Object);
        var car = new SOHModel.Car.Model.Car
        {
            Position = SOHTests.Commons.Environment.FourNodeGraphEnv.Node1Pos,
            CarParkingLayer = parkingFixture.CarParkingLayer
        };
        Assert.Null(car.CurrentEdge);

        // 1. Happy path: car.CurrentEdge is null on a connected graph -> falls back to NearestNode and builds route
        var fullEnv = new SOHTests.Commons.Environment.FourNodeGraphEnv();
        envLayer.SetupGet(l => l.Environment).Returns(fullEnv.GraphEnvironment);
        var route = new SOHModel.Multimodal.Routing.WalkingDrivingMultimodalRoute(envLayer.Object, car, goalPos);
        Assert.True(route.Count >= 1);

        // 2. Empty graph: car.CurrentEdge is null and road snap returns null -> clean ArgumentException
        envLayer.SetupGet(l => l.Environment).Returns(new SpatialGraphEnvironment());
        Assert.Throws<ArgumentException>(() =>
            new SOHModel.Multimodal.Routing.WalkingDrivingMultimodalRoute(envLayer.Object, car, goalPos));
    }

    [Fact]
    public void PetitTaxi_CarRentalRouteHasWaitOverheadAndLayerSupportsAtomicRentReturn()
    {
        var fixture = new FourNodeCarRentalLayerFixture();
        var envLayer = new Moq.Mock<SOHModel.Domain.Graph.ISpatialGraphLayer>();
        envLayer.SetupGet(l => l.Environment).Returns(fixture.FourNodeGraphEnv.GraphEnvironment);

        var taxiRoute = new SOHModel.Multimodal.Routing.WalkingCarDrivingRentalMultimodalRoute(
            envLayer.Object,
            fixture.CarRentalLayer,
            SOHTests.Commons.Environment.FourNodeGraphEnv.Node1Pos,
            SOHTests.Commons.Environment.FourNodeGraphEnv.Node4Pos);

        var expectedSec = SOHModel.Multimodal.Routing.MultimodalRouteCommons.ExpectedTravelTime(taxiRoute);
        Assert.True(expectedSec >= 360, $"Expected Petit Taxi travel time to include 360s hail/fare overhead, got {expectedSec}s");

        // Atomic rent removes taxi from pool; returning it at drop-off makes it available again
        var concrete = (SOHModel.Car.Rental.CarRentalLayer)fixture.CarRentalLayer;
        var rented1 = concrete.TryRentNearest(SOHTests.Commons.Environment.FourNodeGraphEnv.Node2Pos);
        var rented2 = concrete.TryRentNearest(SOHTests.Commons.Environment.FourNodeGraphEnv.Node2Pos);
        Assert.NotNull(rented1);
        Assert.NotNull(rented2);
        Assert.NotEqual(rented1, rented2);
        Assert.Null(concrete.TryRentNearest(SOHTests.Commons.Environment.FourNodeGraphEnv.Node2Pos));

        rented1.Position = SOHTests.Commons.Environment.FourNodeGraphEnv.Node4Pos;
        Assert.True(concrete.Insert(rented1));
        Assert.Equal(rented1, concrete.TryRentNearest(SOHTests.Commons.Environment.FourNodeGraphEnv.Node4Pos));
    }

    [Fact]
    public void WalkingBusDrivingMultimodalRoute_MultipleTransfersPickSingleShortestTriple()
    {
        var env = new SpatialGraphEnvironment();
        var nStart = env.AddNode(0.0, 0.0);
        var nT1a = env.AddNode(0.01, 0.0);
        var nT1b = env.AddNode(0.02, 0.0);
        var nT2a = env.AddNode(0.03, 0.0);
        var nT2b = env.AddNode(0.04, 0.0);
        var nGoal = env.AddNode(0.05, 0.0);

        var both = new[] { Mars.Interfaces.Environments.SpatialModalityType.Walking, Mars.Interfaces.Environments.SpatialModalityType.CarDriving };
        void Link(Mars.Interfaces.Environments.ISpatialNode a, Mars.Interfaces.Environments.ISpatialNode b, double len)
        {
            env.AddEdge(a, b, len, new Dictionary<string, object> { { "length", len }, { "maxspeed", 50 } }, both);
            env.AddEdge(b, a, len, new Dictionary<string, object> { { "length", len }, { "maxspeed", 50 } }, both);
        }

        Link(nStart, nT1a, 500);
        Link(nT1a, nT1b, 600);
        Link(nT1b, nT2a, 500);
        Link(nT2a, nT2b, 600);
        Link(nT2b, nGoal, 500);

        static BusStation MakeStop(string id, Mars.Interfaces.Environments.Position pos, string lines)
        {
            var s = new BusStation { Position = pos };
            s.Update(new Mars.Interfaces.Data.VectorStructuredData
            {
                Geometry = new NetTopologySuite.Geometries.Point(pos.X, pos.Y),
                Data = new Dictionary<string, object> { { "id", id }, { "short_name", id }, { "lines", lines } }
            });
            return s;
        }

        // Two start-side transfer hubs and two goal-side transfer hubs all linked by L2 (4 valid triples)
        var stations = new List<BusStation>
        {
            MakeStop("S", nStart.Position, "L1"),
            MakeStop("T1A", nT1a.Position, "L1,L2"),
            MakeStop("T1B", nT1b.Position, "L1,L2"),
            MakeStop("T2A", nT2a.Position, "L2,L3"),
            MakeStop("T2B", nT2b.Position, "L2,L3"),
            MakeStop("G", nGoal.Position, "L3"),
        };

        var busStationLayer = new Moq.Mock<SOHModel.Bus.Station.IBusStationLayer>();
        busStationLayer.Setup(l => l.Features).Returns(stations.Cast<Mars.Interfaces.Layers.IVectorFeature>().ToList());
        busStationLayer.Setup(l => l.Nearest(It.IsAny<Mars.Interfaces.Environments.Position>(), It.IsAny<Func<BusStation, bool>>()))
            .Returns((Mars.Interfaces.Environments.Position pos, Func<BusStation, bool> pred) =>
                stations.Where(s => pred == null || pred(s))
                    .OrderBy(s => s.Position.DistanceInMTo(pos))
                    .FirstOrDefault());

        var graphLayer = new SOHModel.Domain.Graph.SpatialGraphMediatorLayer { Environment = env };
        var route = new SOHModel.Multimodal.Routing.WalkingBusDrivingMultimodalRoute(
            graphLayer, busStationLayer.Object, nStart.Position, nGoal.Position);

        var busLegs = route.Stops.Where(s => s.ModalChoice == Mars.Interfaces.Environments.ModalChoice.Bus).ToList();
        Assert.Equal(3, busLegs.Count);
    }

    [Fact]
    public void MultiCapableAgent_SetsActiveBusKindForGrandTaxiVsBus_AndReturnsPetitTaxiOnLeave()
    {
        var fixture = new FourNodeCarRentalLayerFixture();
        var env = fixture.FourNodeGraphEnv.GraphEnvironment;
        var envLayer = new SOHModel.Domain.Graph.SpatialGraphMediatorLayer { Environment = env };
        var mockMultimodalLayer = new Moq.Mock<SOHModel.Multimodal.Multimodal.IMultimodalLayer>();
        mockMultimodalLayer.Setup(l => l.Context).Returns(SimulationContext.Start2020InSeconds);

        var startPos = SOHTests.Commons.Environment.FourNodeGraphEnv.Node1Pos;
        var goalPos = SOHTests.Commons.Environment.FourNodeGraphEnv.Node4Pos;

        // 1. ActiveBusKind disambiguation: 6-seat GrandTaxi vs 105-seat Bus
        var stopStart = new BusStation { Position = startPos };
        var stopGoal = new BusStation { Position = goalPos };

        var busLayerMock = new Mock<SOHModel.Bus.Station.IBusStationLayer>();
        busLayerMock.Setup(l => l.Nearest(It.IsAny<Mars.Interfaces.Environments.Position>(), It.IsAny<Func<BusStation, bool>>()))
            .Returns((Mars.Interfaces.Environments.Position p, Func<BusStation, bool> _) =>
                p.DistanceInMTo(startPos) <= p.DistanceInMTo(goalPos) ? stopStart : stopGoal);

        var agent = new ProbeTaxiAgent
        {
            EnvironmentLayer = envLayer,
            MultimodalLayer = mockMultimodalLayer.Object,
            BusStationLayer = busLayerMock.Object,
            CarRentalLayer = fixture.CarRentalLayer,
            Position = startPos
        };

        var busLeg = env.FindShortestRoute(
            env.NearestNode(startPos, Mars.Interfaces.Environments.SpatialModalityType.CarDriving),
            env.NearestNode(goalPos, Mars.Interfaces.Environments.SpatialModalityType.CarDriving),
            e => e.Modalities.Contains(Mars.Interfaces.Environments.SpatialModalityType.CarDriving));

        // Board a 6-seat Grand Taxi
        var gtRoute = new Mars.Interfaces.Environments.MultimodalRoute();
        gtRoute.Add(busLeg, Mars.Interfaces.Environments.ModalChoice.Bus);
        agent.MultimodalRoute = gtRoute;
        // Set up BusDriver so BusStation.Find locates the goal station
        var dummyGtBusRoute = new SOHModel.Bus.Route.BusRoute
        {
            Entries = new List<SOHModel.Bus.Route.BusRouteEntry>
            {
                new(stopStart, stopGoal, 3)
            }
        };
        var gtDriver = new SOHModel.Bus.Model.BusDriver(
            new SOHModel.Bus.Model.BusLayer { EntityManager = new EntityManagerImpl(CsvReader.MapData(ResourcesConstants.BusCsv)) },
            (_, _) => { }) { Line = "GT1", BusRoute = dummyGtBusRoute };
        gtDriver.Bus.PassengerCapacity = 6;
        gtDriver.Bus.Position = startPos;
        stopStart.Buses.Clear();
        stopStart.Enter(gtDriver.Bus);

        Assert.True(agent.EnterForTest(Mars.Interfaces.Environments.ModalChoice.Bus, busLeg));
        Assert.Equal("GrandTaxi", agent.ActiveBusKind);
        Assert.True(agent.LeaveForTest(Mars.Interfaces.Environments.ModalChoice.Bus));

        // Board a regular 105-seat Bus on a fresh route -> resets ActiveBusKind to "Bus"
        var regDriver = new SOHModel.Bus.Model.BusDriver(
            new SOHModel.Bus.Model.BusLayer { EntityManager = new EntityManagerImpl(CsvReader.MapData(ResourcesConstants.BusCsv)) },
            (_, _) => { }) { Line = "L300", BusRoute = dummyGtBusRoute };
        regDriver.Bus.PassengerCapacity = 105;
        regDriver.Bus.Position = startPos;
        stopStart.Buses.Clear();
        stopStart.Enter(regDriver.Bus);

        var regRoute = new Mars.Interfaces.Environments.MultimodalRoute();
        regRoute.Add(busLeg, Mars.Interfaces.Environments.ModalChoice.Bus);
        agent.MultimodalRoute = regRoute;
        Assert.True(agent.EnterForTest(Mars.Interfaces.Environments.ModalChoice.Bus, busLeg));
        Assert.Equal("Bus", agent.ActiveBusKind);
        Assert.True(agent.LeaveForTest(Mars.Interfaces.Environments.ModalChoice.Bus));

        // 2. Petit Taxi enter rents from pool; leave returns car to CarRentalLayer at drop-off
        var taxiRoute = new Mars.Interfaces.Environments.MultimodalRoute();
        taxiRoute.Add(busLeg, Mars.Interfaces.Environments.ModalChoice.CarRentalDriving);
        agent.MultimodalRoute = taxiRoute;
        agent.Position = startPos;
        Assert.True(agent.EnterForTest(Mars.Interfaces.Environments.ModalChoice.CarRentalDriving, busLeg));
        var rented = agent.RentalCar;
        Assert.NotNull(rented);
        Assert.True(env.Entities.ContainsKey(rented));

        Assert.True(agent.LeaveForTest(Mars.Interfaces.Environments.ModalChoice.CarRentalDriving));
        Assert.Null(agent.RentalCar);
        Assert.False(env.Entities.ContainsKey(rented));
        Assert.NotNull(fixture.CarRentalLayer.Nearest(agent.Position));
    }

    private sealed class ProbeTaxiAgent : SOHModel.Multimodal.Model.MultiCapableAgent<SOHModel.Multimodal.Multimodal.IMultimodalLayer>
    {
        public bool EnterForTest(Mars.Interfaces.Environments.ModalChoice modalChoice, Mars.Interfaces.Environments.Route route) =>
            EnterModalType(modalChoice, route);

        public bool LeaveForTest(Mars.Interfaces.Environments.ModalChoice modalChoice) =>
            LeaveModalType(modalChoice);

        public override void Tick() { }
    }
}
