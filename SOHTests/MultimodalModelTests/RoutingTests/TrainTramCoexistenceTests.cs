using System.Collections.Generic;
using System.Linq;
using Mars.Common.IO.Csv;
using Mars.Components.Environments;
using Mars.Core.Data;
using Mars.Interfaces.Data;
using Mars.Interfaces.Environments;
using Mars.Interfaces.Model;
using Mars.Interfaces.Model.Options;
using SOHModel.Multimodal.Model;
using SOHModel.Multimodal.Multimodal;
using SOHModel.Multimodal.Routing;
using SOHModel.Train.Model;
using SOHModel.Train.Route;
using SOHModel.Train.Station;
using SOHModel.Tram.Model;
using SOHModel.Tram.Route;
using SOHModel.Tram.Station;
using SOHTests.Commons.Agent;
using SOHTests.Commons.Layer;
using Xunit;

namespace SOHTests.MultimodalModelTests.RoutingTests;

public class TrainTramCoexistenceTests
{
    private static SpatialGraphEnvironment BuildHamburgTrainEnvironment()
    {
        return new SpatialGraphEnvironment(new SpatialGraphOptions
        {
            GraphImports = new List<Input>
            {
                new()
                {
                    File = ResourcesConstants.HamburgRailStationAreasDriveGraph,
                    InputConfiguration = new InputConfiguration
                    {
                        IsBiDirectedImport = true,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.Walking }
                    }
                },
                new()
                {
                    File = ResourcesConstants.TrainU1Graph,
                    InputConfiguration = new InputConfiguration
                    {
                        NodeIntegrationKind = NodeIntegrationKind.MergeNode,
                        NodeToleranceInMeter = 10,
                        IsBiDirectedImport = true,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.TrainDriving }
                    }
                }
            }
        });
    }

    private static SpatialGraphEnvironment BuildCasablancaTramEnvironment()
    {
        return new SpatialGraphEnvironment(new SpatialGraphOptions
        {
            GraphImports = new List<Input>
            {
                new()
                {
                    File = ResourcesConstants.WalkGraphCasa,
                    InputConfiguration = new InputConfiguration
                    {
                        IsBiDirectedImport = true,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.Walking }
                    }
                },
                new()
                {
                    File = ResourcesConstants.TramT1Graph,
                    InputConfiguration = new InputConfiguration
                    {
                        IsBiDirectedImport = true,
                        NodeIntegrationKind = NodeIntegrationKind.LinkNode,
                        NodeToleranceInMeter = 15,
                        Modalities = new HashSet<SpatialModalityType> { SpatialModalityType.TrainDriving }
                    }
                }
            }
        });
    }

    [Fact]
    public void SettingCapabilityTramFalse_DoesNotDisableTrain()
    {
        var agent = new TestMultiCapableAgent
        {
            CapabilityTrain = true,
            CapabilityTram = false
        };

        Assert.True(agent.CapabilityTrain);
        Assert.False(agent.CapabilityTram);
        Assert.Contains(ModalChoice.Train, agent.Capabilities);
    }

    [Fact]
    public void CitizenInit_DoesNotForceEnableBusOrTram()
    {
        using var mediatorFixture = new MediatorLayerAltonaAltstadtFixture();
        var env = BuildCasablancaTramEnvironment();
        var layer = new TestMultimodalLayer(env);

        var citizen = new Citizen
        {
            MediatorLayer = mediatorFixture.MediatorLayer,
            StartPosition = Position.CreateGeoPosition(-7.6437949, 33.5408451),
            EnvironmentLayer = layer.SpatialGraphMediatorLayer
        };

        citizen.Init(layer);

        Assert.False(citizen.CapabilityBus);
        Assert.False(citizen.CapabilityTram);
        Assert.DoesNotContain(ModalChoice.Bus, citizen.Capabilities);
        Assert.DoesNotContain(ModalChoice.Train, citizen.Capabilities);
    }

    [Fact]
    public void RouteFinder_SelectsTrainWhenOnlyTrainLayerPresent_AndTramWhenOnlyTramLayerPresent()
    {
        // Train-only environment (Hamburg U1)
        using var trainFixture = new TrainRouteLayerFixture();
        var trainEnv = BuildHamburgTrainEnvironment();
        var trainMultimodalLayer = new TestMultimodalLayer(trainEnv)
        {
            TrainStationLayer = trainFixture.TrainStationLayer
        };

        var trainStart = Position.CreateGeoPosition(10.0010703, 53.6769356); // Ochsenzoll
        var trainGoal = Position.CreateGeoPosition(10.033216, 53.628261);    // Klein Borstel
        var trainAgent = new TestMultiCapableAgent
        {
            StartPosition = trainStart,
            ModalChoice = ModalChoice.Train
        };
        trainAgent.Init(trainMultimodalLayer);

        var trainRoute = trainMultimodalLayer.Search(trainAgent, trainStart, trainGoal, ModalChoice.Train);
        Assert.IsType<WalkingTrainDrivingMultimodalRoute>(trainRoute);

        // Tram-only environment (Casablanca T1)
        using var tramFixture = new TramRouteLayerFixture();
        var tramEnv = BuildCasablancaTramEnvironment();
        var tramMultimodalLayer = new TestMultimodalLayer(tramEnv)
        {
            TramStationLayer = tramFixture.TramStationLayer
        };

        var tramStart = Position.CreateGeoPosition(-7.6437949, 33.5408451); // Technopark
        var tramGoal = Position.CreateGeoPosition(-7.6412474, 33.5407512);  // Facultes
        var tramAgent = new TestMultiCapableAgent
        {
            StartPosition = tramStart,
            ModalChoice = ModalChoice.Train
        };
        tramAgent.Init(tramMultimodalLayer);

        var tramRoute = tramMultimodalLayer.Search(tramAgent, tramStart, tramGoal, ModalChoice.Train);
        Assert.IsType<WalkingTramDrivingMultimodalRoute>(tramRoute);
    }

    [Fact]
    public void RouteFinder_WhenBothLayersActiveAndCapabilityTramFalse_RoutesViaTrainOnly()
    {
        using var trainFixture = new TrainRouteLayerFixture();
        using var tramFixture = new TramRouteLayerFixture();
        var trainEnv = BuildHamburgTrainEnvironment();

        var layer = new TestMultimodalLayer(trainEnv)
        {
            TrainStationLayer = trainFixture.TrainStationLayer,
            TramStationLayer = tramFixture.TramStationLayer
        };

        var start = Position.CreateGeoPosition(10.0010703, 53.6769356); // Ochsenzoll
        var goal = Position.CreateGeoPosition(10.033216, 53.628261);    // Klein Borstel
        var agent = new TestMultiCapableAgent
        {
            StartPosition = start,
            CapabilityTrain = true,
            CapabilityTram = false
        };
        agent.Init(layer);

        var route = layer.Search(agent, start, goal, ModalChoice.Train);
        Assert.IsType<WalkingTrainDrivingMultimodalRoute>(route);
    }

    [Fact]
    public void TryEnterModalType_DispatchesByActiveRouteTypeAtColocatedStations()
    {
        // Load the SAME Casablanca T1 station GeoJSON into BOTH TrainStationLayer and TramStationLayer
        // so both layers have co-located stations at identical coordinates.
        var env = BuildCasablancaTramEnvironment();

        var tramStationLayer = new TramStationLayer();
        tramStationLayer.InitLayer(new LayerInitData
        {
            LayerInitConfig = { File = ResourcesConstants.TramStationsT1 }
        });
        var tramRouteLayer = new TramRouteLayer(tramStationLayer);
        tramRouteLayer.InitLayer(
            new LayerInitData { LayerInitConfig = { File = ResourcesConstants.TramT1LineCsv } },
            (_, _) => { }, (_, _) => { });

        var trainStationLayer = new TrainStationLayer();
        trainStationLayer.InitLayer(new LayerInitData
        {
            LayerInitConfig = { File = ResourcesConstants.TramStationsT1 }
        });
        var trainRouteLayer = new TrainRouteLayer(trainStationLayer);
        trainRouteLayer.InitLayer(
            new LayerInitData { LayerInitConfig = { File = ResourcesConstants.TramT1LineCsv } },
            (_, _) => { }, (_, _) => { });

        var multimodalLayer = new TestMultimodalLayer(env)
        {
            TrainStationLayer = trainStationLayer,
            TramStationLayer = tramStationLayer
        };

        var tramLayer = new TramLayer(tramRouteLayer)
        {
            Context = multimodalLayer.Context,
            EntityManager = new EntityManagerImpl(CsvReader.MapData(ResourcesConstants.TramCsv)),
            GraphEnvironment = env
        };
        var trainLayer = new TrainLayer(trainRouteLayer)
        {
            Context = multimodalLayer.Context,
            EntityManager = new EntityManagerImpl(CsvReader.MapData(ResourcesConstants.TrainCsv)),
            GraphEnvironment = env
        };

        // Dock both a Tram and a Train at the exact same starting station (Mekka)
        var tramDriver = new TramDriver(tramLayer, (_, _) => { })
        {
            Line = "T1",
            MinimumBoardingTimeInSeconds = 60
        };
        tramDriver.Tick();

        var trainDriver = new TrainDriver(trainLayer, (_, _) => { })
        {
            Line = "T1",
            MinimumBoardingTimeInSeconds = 60
        };
        trainDriver.Tick();

        var start = tramDriver.CurrentTramRouteEntry.From.Position;
        var goal = tramDriver.CurrentTramRouteEntry.To.Position;

        // Agent 1 has a Tram route -> must board the Tram, NOT the Train
        var tramRider = new TestMultiCapableAgent
        {
            StartPosition = start,
            CapabilityTram = true,
            CapabilityTrain = false
        };
        tramRider.Init(multimodalLayer);
        tramRider.MultimodalRoute = new WalkingTramDrivingMultimodalRoute(
            multimodalLayer.SpatialGraphMediatorLayer, tramStationLayer, start, goal);
        tramRider.Tick();

        Assert.Contains(tramRider, tramDriver.Tram.Passengers);
        Assert.DoesNotContain(tramRider, trainDriver.Train.Passengers);

        // Agent 2 has a Train route -> must board the Train, NOT the Tram
        var trainRider = new TestMultiCapableAgent
        {
            StartPosition = start,
            CapabilityTrain = true,
            CapabilityTram = false
        };
        trainRider.Init(multimodalLayer);
        trainRider.MultimodalRoute = new WalkingTrainDrivingMultimodalRoute(
            multimodalLayer.SpatialGraphMediatorLayer, trainStationLayer, start, goal);
        trainRider.Tick();

        Assert.Contains(trainRider, trainDriver.Train.Passengers);
        Assert.DoesNotContain(trainRider, tramDriver.Tram.Passengers);

        tramStationLayer.Dispose();
        trainStationLayer.Dispose();
    }
}
