import net.minecraft.core.item.Item;
import net.minecraft.core.block.Blocks;
import net.minecraft.core.item.Items;
public class ItemDump {
    public static void main(String[] a) throws Exception {
        try { Class.forName("net.minecraft.core.block.Blocks").getMethod("init").invoke(null); } catch (Throwable t) { System.err.println("Blocks.init: " + t); }
        try { Class.forName("net.minecraft.core.item.Items").getMethod("init").invoke(null); } catch (Throwable t) { System.err.println("Items.init: " + t); }
        int n = 0;
        for (int i = 0; i < Item.itemsList.length; i++) {
            Item it = Item.itemsList[i];
            if (it == null) continue;
            int lim; try { lim = it.getItemStackLimit(null); } catch (Throwable t) { lim = 64; }
            System.out.println(i + "\t" + it.getKey() + "\t" + lim); n++;
        }
        System.err.println(n + " items");
    }
}
