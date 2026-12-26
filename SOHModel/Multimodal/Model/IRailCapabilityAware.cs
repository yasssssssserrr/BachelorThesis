namespace SOHModel.Multimodal.Model;

/// <summary>
///     Disambiguates rail sub-capabilities when both <see cref="Train.Station.ITrainStationLayer" />
///     and <see cref="Tram.Station.ITramStationLayer" /> share <c>ModalChoice.Train</c>.
/// </summary>
public interface IRailCapabilityAware
{
    bool IsTrainAllowed { get; }
    bool IsTramAllowed { get; }

    /// <summary>
    ///     Whether Train routing is permitted when <c>ModalChoice.Train</c> is explicitly requested
    ///     (returns true unless Train was excluded or only Tram was explicitly opted in).
    /// </summary>
    bool CanRouteTrain { get; }

    /// <summary>
    ///     Whether Tram routing is permitted when <c>ModalChoice.Train</c> is explicitly requested
    ///     (returns true unless Tram was excluded or only Train was explicitly opted in).
    /// </summary>
    bool CanRouteTram { get; }
}
