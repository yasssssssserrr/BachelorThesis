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
        var pois = TestVectorPoiLayer.Create(ResolveCasablancaResource("casa_corridor_pois.geojson"));
        var landuse = TestVectorLanduseLayer.Create(ResolveCasablancaResource("casa_corridor_landuse.geojson"));
        var buildings = TestVectorBuildingsLayer.Create(ResolveCasablancaResource("casa_corridor_buildings.geojson"));

        try
        {
            var mediator = new MediatorLayer(landuse, pois, buildings);
            var corridorCenter = Position.CreateGeoPosition(-7.640, 33.545);

            Assert.NotNull(mediator.GetNextPoiOfType(corridorCenter, OsmFeatureCodes.Buildings));
            Assert.NotNull(mediator.GetNextPoiOfType(corridorCenter, OsmFeatureCodes.Residential));
            Assert.NotNull(mediator.GetNextPoiOfType(corridorCenter, OsmFeatureCodes.Commercial));
            Assert.NotNull(mediator.GetNextPoiOfType(corridorCenter, OsmFeatureCodes.ParkLandUse));

            foreach (var group in new[] { OsmGroups.Eat, OsmGroups.Errand, OsmGroups.FreeTime })
            {
                var target = mediator.FindNextNearestLocationForAnyTarget(corridorCenter, group);
                Assert.NotNull(target);
                Assert.InRange(target.Longitude, -7.695, -7.590);
                Assert.InRange(target.Latitude, 33.485, 33.592);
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
