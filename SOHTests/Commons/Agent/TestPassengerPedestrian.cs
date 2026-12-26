using Mars.Interfaces.Environments;
using SOHModel.Bus.Model;
using SOHModel.Ferry.Model;
using SOHModel.Multimodal.Routing;
using SOHModel.Train.Model;
using SOHModel.Tram.Model;

namespace SOHTests.Commons.Agent;

/// <summary>
///     Pedestrian that can use public transit as a passenger (Ferry, Train, Tram, Bus)
///     and records which concrete vehicle instance was boarded.
/// </summary>
public class TestPassengerPedestrian : TestMultiCapableAgent
{
    public Ferry UsedFerry { get; private set; }
    public Train UsedTrain { get; private set; }
    public Tram UsedTram { get; private set; }
    public Bus UsedBus { get; private set; }

    protected override bool EnterModalType(ModalChoice modalChoice, Route route)
    {
        switch (modalChoice)
        {
            case ModalChoice.Ferry:
            {
                var station = FerryStationLayer?.Nearest(Position);
                var ferry = station?.Find(route.Goal);
                var ok = TryEnterVehicleAsPassenger(ferry, this);
                if (ok)
                {
                    UsedFerry = ferry;
                    HasUsedFerry = true;
                }

                return ok;
            }

            case ModalChoice.Train:
            {
                if (MultimodalRoute is WalkingTramDrivingMultimodalRoute ||
                    (MultimodalRoute is not WalkingTrainDrivingMultimodalRoute && TrainStationLayer == null))
                {
                    var tramStation = TramStationLayer?.Nearest(Position);
                    var tram = tramStation?.Find(route.Goal);
                    if (TryEnterVehicleAsPassenger(tram, this))
                    {
                        UsedTram = tram;
                        HasUsedTrain = true;
                        return true;
                    }

                    return false;
                }

                var trainStation = TrainStationLayer?.Nearest(Position);
                var train = trainStation?.Find(route.Goal);
                if (TryEnterVehicleAsPassenger(train, this))
                {
                    UsedTrain = train;
                    HasUsedTrain = true;
                    return true;
                }

                return false;
            }

            case ModalChoice.Bus:
            {
                var station = BusStationLayer?.Nearest(Position);
                var bus = station?.Find(route.Goal);
                var ok = TryEnterVehicleAsPassenger(bus, this);
                if (ok)
                {
                    UsedBus = bus;
                    HasUsedBus = true;
                }

                return ok;
            }

            default:
                return base.EnterModalType(modalChoice, route);
        }
    }
}
