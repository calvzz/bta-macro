import com.mojang.nbt.NbtIo;
import com.mojang.nbt.tags.*;
import net.minecraft.core.block.entity.*;
import net.minecraft.core.item.ItemStack;
import net.minecraft.core.world.save.mcregion.RegionFile;
import java.io.*;
public class CheckTE {
    public static void main(String[] a) throws Exception {
        try { Class.forName("net.minecraft.core.block.Blocks").getMethod("init").invoke(null); } catch (Throwable t) {}
        try { Class.forName("net.minecraft.core.item.Items").getMethod("init").invoke(null); } catch (Throwable t) {}
        RegionFile rf = new RegionFile(new File(a[0]));
        DataInputStream in = rf.getChunkDataInputStream(1, 1);
        CompoundTag root = NbtIo.read(in), lvl = root.getCompound("Level");
        ListTag tes = lvl.getList("TileEntities");
        for (int i = 0; i < tes.tagCount(); i++) {
            CompoundTag t = (CompoundTag) tes.tagAt(i);
            String id = t.getString("id");
            String at = t.getInteger("x") + " " + t.getInteger("y") + " " + t.getInteger("z");
            if (id.contains("chest")) {
                TileEntityChest c = new TileEntityChest(); c.readFromNBT(t);
                StringBuilder sb = new StringBuilder(); int total = 0;
                for (int s = 0; s < c.getContainerSize(); s++) { ItemStack st = c.getItem(s); if (st != null) { total += st.stackSize; sb.append(" [" + s + "]" + st.getItem().getKey() + ":" + st.getMetadata() + "x" + st.stackSize); } }
                System.out.println("chest  " + at + " total " + total + sb);
            } else if (id.contains("furnace")) {
                if (id.contains("blast")) {
                    TileEntityFurnaceBlast f = new TileEntityFurnaceBlast(); f.readFromNBT(t);
                    StringBuilder sb = new StringBuilder();
                    String[] slot = {"in", "in2", "fuel", "out"};
                    for (int s = 0; s < 4; s++) { ItemStack st = f.getItem(s); if (st != null) sb.append(" " + slot[s] + "=" + st.getItem().getKey() + ":" + st.getMetadata() + "x" + st.stackSize); }
                    System.out.println("blast   " + at + sb);
                    continue;
                }
                TileEntityFurnace f = new TileEntityFurnace(); f.readFromNBT(t);
                StringBuilder sb = new StringBuilder();
                String[] slot = {"in", "fuel", "out"};
                for (int s = 0; s < 3; s++) { ItemStack st = f.getItem(s); if (st != null) sb.append(" " + slot[s] + "=" + st.getItem().getKey() + ":" + st.getMetadata() + "x" + st.stackSize); }
                System.out.println((id.contains("blast") ? "blast  " : "furnace") + " " + at + sb);
            } else if (id.contains("basket")) {
                TileEntityBasket b = new TileEntityBasket(); b.readFromNBT(t);
                System.out.println("basket " + at + " units " + b.getNumUnitsInside() + "/" + b.getMaxUnits());
            }
        }
    }
}
