using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Mars.Common.IO.Csv;
using Mars.Components.Environments;
using Mars.Core.Data;
using Mars.Interfaces;
using Mars.Interfaces.Model;
using Mars.Interfaces.Model.Options;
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
        Assert.True(expectedSec >= 240, $"Expected Petit Taxi travel time to include 240s hail/fare overhead, got {expectedSec}s");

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
}
