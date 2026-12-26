using System;
using System.IO;
using Mars.Interfaces.Environments;
using SOHModel.Domain.Common;
using SOHModel.Multimodal.Layers;
using SOHTests.Commons.Layer;
using Xunit;

namespace SOHTests.MultimodalModelTests.CitizenTests;

public class CasablancaMediatorLayerTests
{
    private static string ResolveCasablancaResource(string fileName)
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
    public void CasablancaMediatorLayer_ResolvesBuildingsLanduseAndPoiGroups()
    {
        var pois = TestVectorPoiLayer.Create(ResolveCasablancaResource("casa_sidi_maarouf_pois_clean.geojson"));
        var landuse = TestVectorLanduseLayer.Create(ResolveCasablancaResource("casa_landuse.geojson"));
        var buildings = TestVectorBuildingsLayer.Create(ResolveCasablancaResource("casa_buildings.geojson"));

        try
        {
            var mediator = new MediatorLayer(landuse, pois, buildings);
            var sidiMaaroufCenter = Position.CreateGeoPosition(-7.648, 33.529);

            // Buildings (1500), Landuse (Residential 7203, Commercial 7209, ParkLandUse 7202), and repaired POIs
            Assert.NotNull(mediator.GetNextPoiOfType(sidiMaaroufCenter, OsmFeatureCodes.Buildings));
            Assert.NotNull(mediator.GetNextPoiOfType(sidiMaaroufCenter, OsmFeatureCodes.Residential));
            Assert.NotNull(mediator.GetNextPoiOfType(sidiMaaroufCenter, OsmFeatureCodes.Commercial));
            Assert.NotNull(mediator.GetNextPoiOfType(sidiMaaroufCenter, OsmFeatureCodes.ParkLandUse));
            Assert.NotNull(mediator.GetNextPoiOfType(sidiMaaroufCenter, OsmFeatureCodes.Postoffice));
            Assert.NotNull(mediator.GetNextPoiOfType(sidiMaaroufCenter, OsmFeatureCodes.SportsShop));

            // All Citizen activity groups resolve inside Sidi Maârouf bounds
            foreach (var group in new[] { OsmGroups.Eat, OsmGroups.Errand, OsmGroups.FreeTime })
            {
                var target = mediator.FindNextNearestLocationForAnyTarget(sidiMaaroufCenter, group);
                Assert.NotNull(target);
                Assert.InRange(target.Longitude, -7.70, -7.60);
                Assert.InRange(target.Latitude, 33.47, 33.56);
            }
        }
        finally
        {
            buildings.Dispose();
            landuse.Dispose();
            pois.Dispose();
        }
    }
}
