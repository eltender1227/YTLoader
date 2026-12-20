// Motor Vulkan: carga vulkan-1.dll en tiempo de ejecucion (no hace falta el SDK para usar el programa).
#define VK_NO_PROTOTYPES
#define VK_USE_PLATFORM_WIN32_KHR
#include "common.h"
#include <algorithm>
#include <vulkan/vulkan.h>
#include "shaders.h"

#define INST_FNS(X) X(vkDestroyInstance) X(vkEnumeratePhysicalDevices) X(vkGetPhysicalDeviceProperties) \
    X(vkGetPhysicalDeviceQueueFamilyProperties) X(vkGetPhysicalDeviceMemoryProperties) X(vkCreateDevice) \
    X(vkGetDeviceProcAddr) X(vkDestroySurfaceKHR) X(vkGetPhysicalDeviceSurfaceSupportKHR) \
    X(vkGetPhysicalDeviceSurfaceCapabilitiesKHR) X(vkGetPhysicalDeviceSurfaceFormatsKHR) \
    X(vkGetPhysicalDeviceSurfacePresentModesKHR) X(vkCreateWin32SurfaceKHR)
#define DEV_FNS(X) X(vkDestroyDevice) X(vkGetDeviceQueue) X(vkCreateSwapchainKHR) X(vkDestroySwapchainKHR) \
    X(vkGetSwapchainImagesKHR) X(vkAcquireNextImageKHR) X(vkQueuePresentKHR) X(vkCreateImage) X(vkDestroyImage) \
    X(vkGetImageMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindImageMemory) X(vkCreateImageView) \
    X(vkDestroyImageView) X(vkCreateRenderPass) X(vkDestroyRenderPass) X(vkCreateFramebuffer) X(vkDestroyFramebuffer) \
    X(vkCreateShaderModule) X(vkDestroyShaderModule) X(vkCreatePipelineLayout) X(vkDestroyPipelineLayout) \
    X(vkCreateGraphicsPipelines) X(vkDestroyPipeline) X(vkCreateBuffer) X(vkDestroyBuffer) \
    X(vkGetBufferMemoryRequirements) X(vkBindBufferMemory) X(vkMapMemory) X(vkUnmapMemory) X(vkCreateCommandPool) \
    X(vkDestroyCommandPool) X(vkAllocateCommandBuffers) X(vkResetCommandBuffer) X(vkBeginCommandBuffer) \
    X(vkEndCommandBuffer) X(vkCmdBeginRenderPass) X(vkCmdEndRenderPass) X(vkCmdBindPipeline) X(vkCmdSetViewport) \
    X(vkCmdSetScissor) X(vkCmdBindVertexBuffers) X(vkCmdPushConstants) X(vkCmdDraw) X(vkCreateSemaphore) \
    X(vkDestroySemaphore) X(vkCreateFence) X(vkDestroyFence) X(vkWaitForFences) X(vkResetFences) X(vkQueueSubmit) \
    X(vkDeviceWaitIdle)
#define DECL(n) static PFN_##n n;
INST_FNS(DECL)
DEV_FNS(DECL)
static PFN_vkGetInstanceProcAddr pGipa;
static PFN_vkCreateInstance pCreateInstance;

namespace {

struct VkR : Renderer {
    HINSTANCE lib = nullptr;
    VkInstance inst = VK_NULL_HANDLE;
    VkSurfaceKHR surf = VK_NULL_HANDLE;
    VkPhysicalDevice pd = VK_NULL_HANDLE;
    VkDevice dev = VK_NULL_HANDLE;
    uint32_t qf = 0;
    VkQueue q = VK_NULL_HANDLE;
    VkSwapchainKHR sc = VK_NULL_HANDLE;
    VkFormat fmt = VK_FORMAT_UNDEFINED;
    VkExtent2D ext{};
    std::vector<VkImage> imgs;
    std::vector<VkImageView> views;
    std::vector<VkFramebuffer> fbs;
    std::vector<VkSemaphore> semRen;
    VkImage dImg = VK_NULL_HANDLE;
    VkDeviceMemory dMem = VK_NULL_HANDLE;
    VkImageView dView = VK_NULL_HANDLE;
    VkRenderPass rp = VK_NULL_HANDLE;
    VkPipelineLayout pl = VK_NULL_HANDLE;
    VkPipeline pipe = VK_NULL_HANDLE;
    VkBuffer vb = VK_NULL_HANDLE;
    VkDeviceMemory vbMem = VK_NULL_HANDLE;
    VkCommandPool pool = VK_NULL_HANDLE;
    VkCommandBuffer cb = VK_NULL_HANDLE;
    VkSemaphore semAcq = VK_NULL_HANDLE;
    VkFence fence = VK_NULL_HANDLE;
    HWND wnd = nullptr;
    bool ready = false;

    static std::wstring e(const char* what, VkResult r) { return hrText(widen(what).c_str(), (long) r); }

    uint32_t memType(uint32_t bits, VkMemoryPropertyFlags want) {
        VkPhysicalDeviceMemoryProperties mp;
        vkGetPhysicalDeviceMemoryProperties(pd, &mp);
        for (uint32_t i = 0; i < mp.memoryTypeCount; i++)
            if ((bits & (1u << i)) && (mp.memoryTypes[i].propertyFlags & want) == want) return i;
        return 0xFFFFFFFFu;
    }

    void dropSwapchain() {
        if (!dev) return;
        vkDeviceWaitIdle(dev);
        for (auto f : fbs) vkDestroyFramebuffer(dev, f, nullptr);
        fbs.clear();
        for (auto v : views) vkDestroyImageView(dev, v, nullptr);
        views.clear();
        for (auto s : semRen) vkDestroySemaphore(dev, s, nullptr);
        semRen.clear();
        if (dView) vkDestroyImageView(dev, dView, nullptr);
        if (dImg) vkDestroyImage(dev, dImg, nullptr);
        if (dMem) vkFreeMemory(dev, dMem, nullptr);
        dView = VK_NULL_HANDLE; dImg = VK_NULL_HANDLE; dMem = VK_NULL_HANDLE;
        if (sc) vkDestroySwapchainKHR(dev, sc, nullptr);
        sc = VK_NULL_HANDLE;
    }

    std::wstring makeSwapchain() {
        VkSurfaceCapabilitiesKHR caps;
        VkResult r = vkGetPhysicalDeviceSurfaceCapabilitiesKHR(pd, surf, &caps);
        if (r != VK_SUCCESS) return e("capacidades de superficie", r);
        VkExtent2D ex = caps.currentExtent;
        if (ex.width == 0xFFFFFFFFu) { RECT rc; GetClientRect(wnd, &rc); ex.width = rc.right; ex.height = rc.bottom; }
        if (ex.width == 0 || ex.height == 0) return L"superficie de tamano 0";
        ext = ex;

        uint32_t nf = 0;
        vkGetPhysicalDeviceSurfaceFormatsKHR(pd, surf, &nf, nullptr);
        std::vector<VkSurfaceFormatKHR> fmts(nf);
        vkGetPhysicalDeviceSurfaceFormatsKHR(pd, surf, &nf, fmts.data());
        if (nf == 0) return L"sin formatos de superficie";
        VkSurfaceFormatKHR pick = fmts[0];
        for (auto& f : fmts)
            if ((f.format == VK_FORMAT_R8G8B8A8_UNORM || f.format == VK_FORMAT_B8G8R8A8_UNORM) &&
                f.colorSpace == VK_COLOR_SPACE_SRGB_NONLINEAR_KHR) { pick = f; break; }
        if (fmt != VK_FORMAT_UNDEFINED && fmt != pick.format) return L"cambio de formato";
        fmt = pick.format;

        uint32_t nm = 0;
        vkGetPhysicalDeviceSurfacePresentModesKHR(pd, surf, &nm, nullptr);
        std::vector<VkPresentModeKHR> modes(nm);
        vkGetPhysicalDeviceSurfacePresentModesKHR(pd, surf, &nm, modes.data());
        VkPresentModeKHR pm = VK_PRESENT_MODE_FIFO_KHR;
        for (auto m : modes) if (m == VK_PRESENT_MODE_MAILBOX_KHR) pm = m;
        for (auto m : modes) if (m == VK_PRESENT_MODE_IMMEDIATE_KHR) pm = m;     // sin VSync si se puede

        uint32_t count = caps.minImageCount + 1;
        if (caps.maxImageCount > 0 && count > caps.maxImageCount) count = caps.maxImageCount;
        VkSwapchainCreateInfoKHR sci{VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR};
        sci.surface = surf; sci.minImageCount = count;
        sci.imageFormat = pick.format; sci.imageColorSpace = pick.colorSpace; sci.imageExtent = ex;
        sci.imageArrayLayers = 1; sci.imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;
        sci.imageSharingMode = VK_SHARING_MODE_EXCLUSIVE; sci.preTransform = caps.currentTransform;
        sci.compositeAlpha = (caps.supportedCompositeAlpha & VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR)
            ? VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR : VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR;
        sci.presentMode = pm; sci.clipped = VK_TRUE;
        r = vkCreateSwapchainKHR(dev, &sci, nullptr, &sc);
        if (r != VK_SUCCESS) return e("vkCreateSwapchainKHR", r);

        uint32_t ni = 0;
        vkGetSwapchainImagesKHR(dev, sc, &ni, nullptr);
        imgs.resize(ni);
        vkGetSwapchainImagesKHR(dev, sc, &ni, imgs.data());

        VkImageCreateInfo ici{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
        ici.imageType = VK_IMAGE_TYPE_2D; ici.format = VK_FORMAT_D16_UNORM; ici.extent = {ex.width, ex.height, 1};
        ici.mipLevels = 1; ici.arrayLayers = 1; ici.samples = VK_SAMPLE_COUNT_1_BIT; ici.tiling = VK_IMAGE_TILING_OPTIMAL;
        ici.usage = VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT; ici.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
        ici.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
        r = vkCreateImage(dev, &ici, nullptr, &dImg);
        if (r != VK_SUCCESS) return e("imagen de profundidad", r);
        VkMemoryRequirements mr;
        vkGetImageMemoryRequirements(dev, dImg, &mr);
        VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        mai.allocationSize = mr.size;
        mai.memoryTypeIndex = memType(mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
        if (mai.memoryTypeIndex == 0xFFFFFFFFu) return L"sin memoria para profundidad";
        r = vkAllocateMemory(dev, &mai, nullptr, &dMem);
        if (r != VK_SUCCESS) return e("memoria de profundidad", r);
        vkBindImageMemory(dev, dImg, dMem, 0);
        VkImageViewCreateInfo dv{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
        dv.image = dImg; dv.viewType = VK_IMAGE_VIEW_TYPE_2D; dv.format = VK_FORMAT_D16_UNORM;
        dv.subresourceRange = {VK_IMAGE_ASPECT_DEPTH_BIT, 0, 1, 0, 1};
        r = vkCreateImageView(dev, &dv, nullptr, &dView);
        if (r != VK_SUCCESS) return e("vista de profundidad", r);

        if (!rp) {
            VkAttachmentDescription at[2]{};
            at[0].format = fmt; at[0].samples = VK_SAMPLE_COUNT_1_BIT;
            at[0].loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR; at[0].storeOp = VK_ATTACHMENT_STORE_OP_STORE;
            at[0].stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE; at[0].stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
            at[0].initialLayout = VK_IMAGE_LAYOUT_UNDEFINED; at[0].finalLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
            at[1].format = VK_FORMAT_D16_UNORM; at[1].samples = VK_SAMPLE_COUNT_1_BIT;
            at[1].loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR; at[1].storeOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
            at[1].stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE; at[1].stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
            at[1].initialLayout = VK_IMAGE_LAYOUT_UNDEFINED; at[1].finalLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;
            VkAttachmentReference cr{0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
            VkAttachmentReference dr{1, VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL};
            VkSubpassDescription sp{};
            sp.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS;
            sp.colorAttachmentCount = 1; sp.pColorAttachments = &cr; sp.pDepthStencilAttachment = &dr;
            VkSubpassDependency dep{};
            dep.srcSubpass = VK_SUBPASS_EXTERNAL; dep.dstSubpass = 0;
            dep.srcStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_EARLY_FRAGMENT_TESTS_BIT;
            dep.dstStageMask = dep.srcStageMask;
            dep.dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT;
            VkRenderPassCreateInfo rpi{VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO};
            rpi.attachmentCount = 2; rpi.pAttachments = at; rpi.subpassCount = 1; rpi.pSubpasses = &sp;
            rpi.dependencyCount = 1; rpi.pDependencies = &dep;
            r = vkCreateRenderPass(dev, &rpi, nullptr, &rp);
            if (r != VK_SUCCESS) return e("vkCreateRenderPass", r);
        }
        views.resize(ni); fbs.resize(ni); semRen.resize(ni);
        for (uint32_t i = 0; i < ni; i++) {
            VkImageViewCreateInfo iv{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
            iv.image = imgs[i]; iv.viewType = VK_IMAGE_VIEW_TYPE_2D; iv.format = fmt;
            iv.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
            r = vkCreateImageView(dev, &iv, nullptr, &views[i]);
            if (r != VK_SUCCESS) return e("vista de color", r);
            VkImageView att[2] = {views[i], dView};
            VkFramebufferCreateInfo fi{VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO};
            fi.renderPass = rp; fi.attachmentCount = 2; fi.pAttachments = att;
            fi.width = ex.width; fi.height = ex.height; fi.layers = 1;
            r = vkCreateFramebuffer(dev, &fi, nullptr, &fbs[i]);
            if (r != VK_SUCCESS) return e("framebuffer", r);
            VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
            r = vkCreateSemaphore(dev, &si, nullptr, &semRen[i]);
            if (r != VK_SUCCESS) return e("semaforo", r);
        }
        return L"";
    }

    bool init(HWND wd, int, int, std::wstring& err) override {
        wnd = wd;
        lib = LoadLibraryW(L"vulkan-1.dll");
        if (!lib) { err = L"No se encontro vulkan-1.dll (instala los drivers de tu GPU)"; return false; }
        pGipa = (PFN_vkGetInstanceProcAddr) GetProcAddress(lib, "vkGetInstanceProcAddr");
        if (!pGipa) { err = L"vulkan-1.dll no es valida"; return false; }
        pCreateInstance = (PFN_vkCreateInstance) pGipa(nullptr, "vkCreateInstance");
        if (!pCreateInstance) { err = L"vkCreateInstance no existe"; return false; }

        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.pApplicationName = "Clawd3D"; app.apiVersion = VK_API_VERSION_1_0;
        const char* iext[] = {"VK_KHR_surface", "VK_KHR_win32_surface"};
        VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ii.pApplicationInfo = &app; ii.enabledExtensionCount = 2; ii.ppEnabledExtensionNames = iext;
        VkResult r = pCreateInstance(&ii, nullptr, &inst);
        if (r != VK_SUCCESS) { err = e("vkCreateInstance", r); return false; }
#define LOADI(n) n = (PFN_##n) pGipa(inst, #n);
        INST_FNS(LOADI)

        VkWin32SurfaceCreateInfoKHR wi{VK_STRUCTURE_TYPE_WIN32_SURFACE_CREATE_INFO_KHR};
        wi.hinstance = GetModuleHandleW(nullptr); wi.hwnd = wnd;
        r = vkCreateWin32SurfaceKHR(inst, &wi, nullptr, &surf);
        if (r != VK_SUCCESS) { err = e("vkCreateWin32SurfaceKHR", r); return false; }

        uint32_t np = 0;
        vkEnumeratePhysicalDevices(inst, &np, nullptr);
        if (np == 0) { err = L"No hay GPU compatible con Vulkan"; return false; }
        std::vector<VkPhysicalDevice> pds(np);
        vkEnumeratePhysicalDevices(inst, &np, pds.data());
        bool found = false;
        VkPhysicalDeviceProperties best{};
        for (auto p : pds) {
            uint32_t nq = 0;
            vkGetPhysicalDeviceQueueFamilyProperties(p, &nq, nullptr);
            std::vector<VkQueueFamilyProperties> qs(nq);
            vkGetPhysicalDeviceQueueFamilyProperties(p, &nq, qs.data());
            for (uint32_t i = 0; i < nq; i++) {
                VkBool32 sup = VK_FALSE;
                vkGetPhysicalDeviceSurfaceSupportKHR(p, i, surf, &sup);
                if ((qs[i].queueFlags & VK_QUEUE_GRAPHICS_BIT) && sup) {
                    VkPhysicalDeviceProperties pr;
                    vkGetPhysicalDeviceProperties(p, &pr);
                    if (!found || pr.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) { pd = p; qf = i; best = pr; found = true; }
                    break;
                }
            }
        }
        if (!found) { err = L"Ninguna GPU puede dibujar en esta ventana"; return false; }
        gpu = widen(best.deviceName);

        float prio = 1.f;
        VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        qi.queueFamilyIndex = qf; qi.queueCount = 1; qi.pQueuePriorities = &prio;
        const char* dext[] = {"VK_KHR_swapchain"};
        VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        di.queueCreateInfoCount = 1; di.pQueueCreateInfos = &qi; di.enabledExtensionCount = 1; di.ppEnabledExtensionNames = dext;
        r = vkCreateDevice(pd, &di, nullptr, &dev);
        if (r != VK_SUCCESS) { err = e("vkCreateDevice", r); return false; }
#define LOADD(n) n = (PFN_##n) vkGetDeviceProcAddr(dev, #n);
        DEV_FNS(LOADD)
        vkGetDeviceQueue(dev, qf, 0, &q);

        std::wstring se = makeSwapchain();
        if (!se.empty()) { err = se; return false; }

        VkShaderModule vs, fs;
        VkShaderModuleCreateInfo smi{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        smi.codeSize = kVertSize; smi.pCode = kVert;
        r = vkCreateShaderModule(dev, &smi, nullptr, &vs);
        if (r != VK_SUCCESS) { err = e("shader de vertices", r); return false; }
        smi.codeSize = kFragSize; smi.pCode = kFrag;
        r = vkCreateShaderModule(dev, &smi, nullptr, &fs);
        if (r != VK_SUCCESS) { err = e("shader de fragmentos", r); return false; }
        VkPipelineShaderStageCreateInfo st[2]{};
        st[0].sType = st[1].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        st[0].stage = VK_SHADER_STAGE_VERTEX_BIT; st[0].module = vs; st[0].pName = "main";
        st[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT; st[1].module = fs; st[1].pName = "main";
        VkVertexInputBindingDescription bd{0, 24, VK_VERTEX_INPUT_RATE_VERTEX};
        VkVertexInputAttributeDescription ad[2] = {{0, 0, VK_FORMAT_R32G32B32_SFLOAT, 0}, {1, 0, VK_FORMAT_R32G32B32_SFLOAT, 12}};
        VkPipelineVertexInputStateCreateInfo vi{VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
        vi.vertexBindingDescriptionCount = 1; vi.pVertexBindingDescriptions = &bd;
        vi.vertexAttributeDescriptionCount = 2; vi.pVertexAttributeDescriptions = ad;
        VkPipelineInputAssemblyStateCreateInfo ia{VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO};
        ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
        VkPipelineViewportStateCreateInfo vp{VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO};
        vp.viewportCount = 1; vp.scissorCount = 1;
        VkPipelineRasterizationStateCreateInfo rs{VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO};
        rs.polygonMode = VK_POLYGON_MODE_FILL; rs.cullMode = VK_CULL_MODE_NONE;
        rs.frontFace = VK_FRONT_FACE_COUNTER_CLOCKWISE; rs.lineWidth = 1.f;
        VkPipelineMultisampleStateCreateInfo ms{VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO};
        ms.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
        VkPipelineDepthStencilStateCreateInfo ds{VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO};
        ds.depthTestEnable = VK_TRUE; ds.depthWriteEnable = VK_TRUE; ds.depthCompareOp = VK_COMPARE_OP_LESS;
        VkPipelineColorBlendAttachmentState cba{};
        cba.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT | VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT;
        VkPipelineColorBlendStateCreateInfo cbs{VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO};
        cbs.attachmentCount = 1; cbs.pAttachments = &cba;
        VkDynamicState dyn[2] = {VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR};
        VkPipelineDynamicStateCreateInfo dys{VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO};
        dys.dynamicStateCount = 2; dys.pDynamicStates = dyn;
        VkPushConstantRange pcr{VK_SHADER_STAGE_VERTEX_BIT, 0, 128};
        VkPipelineLayoutCreateInfo pli{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        pli.pushConstantRangeCount = 1; pli.pPushConstantRanges = &pcr;
        r = vkCreatePipelineLayout(dev, &pli, nullptr, &pl);
        if (r != VK_SUCCESS) { err = e("pipeline layout", r); return false; }
        VkGraphicsPipelineCreateInfo gp{VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO};
        gp.stageCount = 2; gp.pStages = st; gp.pVertexInputState = &vi; gp.pInputAssemblyState = &ia;
        gp.pViewportState = &vp; gp.pRasterizationState = &rs; gp.pMultisampleState = &ms;
        gp.pDepthStencilState = &ds; gp.pColorBlendState = &cbs; gp.pDynamicState = &dys;
        gp.layout = pl; gp.renderPass = rp; gp.subpass = 0;
        r = vkCreateGraphicsPipelines(dev, VK_NULL_HANDLE, 1, &gp, nullptr, &pipe);
        vkDestroyShaderModule(dev, vs, nullptr);
        vkDestroyShaderModule(dev, fs, nullptr);
        if (r != VK_SUCCESS) { err = e("vkCreateGraphicsPipelines", r); return false; }

        std::vector<float> d = cubeVerts();
        VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bi.size = d.size() * sizeof(float); bi.usage = VK_BUFFER_USAGE_VERTEX_BUFFER_BIT; bi.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
        r = vkCreateBuffer(dev, &bi, nullptr, &vb);
        if (r != VK_SUCCESS) { err = e("buffer de vertices", r); return false; }
        VkMemoryRequirements mr;
        vkGetBufferMemoryRequirements(dev, vb, &mr);
        VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        mai.allocationSize = mr.size;
        mai.memoryTypeIndex = memType(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
        if (mai.memoryTypeIndex == 0xFFFFFFFFu) { err = L"sin memoria visible para vertices"; return false; }
        r = vkAllocateMemory(dev, &mai, nullptr, &vbMem);
        if (r != VK_SUCCESS) { err = e("memoria de vertices", r); return false; }
        vkBindBufferMemory(dev, vb, vbMem, 0);
        void* map = nullptr;
        vkMapMemory(dev, vbMem, 0, bi.size, 0, &map);
        std::memcpy(map, d.data(), bi.size);
        vkUnmapMemory(dev, vbMem);

        VkCommandPoolCreateInfo pci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT; pci.queueFamilyIndex = qf;
        r = vkCreateCommandPool(dev, &pci, nullptr, &pool);
        if (r != VK_SUCCESS) { err = e("command pool", r); return false; }
        VkCommandBufferAllocateInfo cai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        cai.commandPool = pool; cai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; cai.commandBufferCount = 1;
        r = vkAllocateCommandBuffers(dev, &cai, &cb);
        if (r != VK_SUCCESS) { err = e("command buffer", r); return false; }
        VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
        vkCreateSemaphore(dev, &si, nullptr, &semAcq);
        VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        fi.flags = VK_FENCE_CREATE_SIGNALED_BIT;
        vkCreateFence(dev, &fi, nullptr, &fence);
        ready = true;
        return true;
    }

    void resize(int, int) override {
        if (!ready) return;
        dropSwapchain();
        makeSwapchain();
    }

    ~VkR() override {
        if (dev) {
            vkDeviceWaitIdle(dev);
            dropSwapchain();
            if (fence) vkDestroyFence(dev, fence, nullptr);
            if (semAcq) vkDestroySemaphore(dev, semAcq, nullptr);
            if (pool) vkDestroyCommandPool(dev, pool, nullptr);
            if (vb) vkDestroyBuffer(dev, vb, nullptr);
            if (vbMem) vkFreeMemory(dev, vbMem, nullptr);
            if (pipe) vkDestroyPipeline(dev, pipe, nullptr);
            if (pl) vkDestroyPipelineLayout(dev, pl, nullptr);
            if (rp) vkDestroyRenderPass(dev, rp, nullptr);
            vkDestroyDevice(dev, nullptr);
        }
        if (inst) {
            if (surf) vkDestroySurfaceKHR(inst, surf, nullptr);
            vkDestroyInstance(inst, nullptr);
        }
        if (lib) FreeLibrary(lib);
    }

    bool frame(const Scene& s) override {
        if (!ready) return false;
        if (!sc) { dropSwapchain(); if (!makeSwapchain().empty()) return true; }
        vkWaitForFences(dev, 1, &fence, VK_TRUE, UINT64_MAX);
        uint32_t idx = 0;
        VkResult r = vkAcquireNextImageKHR(dev, sc, UINT64_MAX, semAcq, VK_NULL_HANDLE, &idx);
        if (r == VK_ERROR_OUT_OF_DATE_KHR) { dropSwapchain(); makeSwapchain(); return true; }
        if (r != VK_SUCCESS && r != VK_SUBOPTIMAL_KHR) return false;
        vkResetFences(dev, 1, &fence);
        vkResetCommandBuffer(cb, 0);
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        vkBeginCommandBuffer(cb, &bi);
        VkClearValue cv[2];
        cv[0].color = {{0.122f, 0.118f, 0.114f, 1.f}};
        cv[1].depthStencil = {1.f, 0};
        VkRenderPassBeginInfo rb{VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO};
        rb.renderPass = rp; rb.framebuffer = fbs[idx]; rb.renderArea = {{0, 0}, ext};
        rb.clearValueCount = 2; rb.pClearValues = cv;
        vkCmdBeginRenderPass(cb, &rb, VK_SUBPASS_CONTENTS_INLINE);
        vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, pipe);
        VkViewport vpt{0, 0, (float) ext.width, (float) ext.height, 0.f, 1.f};
        VkRect2D scr{{0, 0}, ext};
        vkCmdSetViewport(cb, 0, 1, &vpt);
        vkCmdSetScissor(cb, 0, 1, &scr);
        VkDeviceSize off = 0;
        vkCmdBindVertexBuffers(cb, 0, 1, &vb, &off);
        forEachDraw(s, (float) ext.width / ext.height, PROJ_VK, [&](const DrawData& d) {
            vkCmdPushConstants(cb, pl, VK_SHADER_STAGE_VERTEX_BIT, 0, 128, &d);
            vkCmdDraw(cb, 36, 1, 0, 0);
        });
        vkCmdEndRenderPass(cb);
        vkEndCommandBuffer(cb);
        VkPipelineStageFlags wait = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
        VkSubmitInfo sub{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        sub.waitSemaphoreCount = 1; sub.pWaitSemaphores = &semAcq; sub.pWaitDstStageMask = &wait;
        sub.commandBufferCount = 1; sub.pCommandBuffers = &cb;
        sub.signalSemaphoreCount = 1; sub.pSignalSemaphores = &semRen[idx];
        if (vkQueueSubmit(q, 1, &sub, fence) != VK_SUCCESS) return false;
        VkPresentInfoKHR pi{VK_STRUCTURE_TYPE_PRESENT_INFO_KHR};
        pi.waitSemaphoreCount = 1; pi.pWaitSemaphores = &semRen[idx];
        pi.swapchainCount = 1; pi.pSwapchains = &sc; pi.pImageIndices = &idx;
        r = vkQueuePresentKHR(q, &pi);
        if (r == VK_ERROR_OUT_OF_DATE_KHR || r == VK_SUBOPTIMAL_KHR) { dropSwapchain(); makeSwapchain(); return true; }
        return r == VK_SUCCESS;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeVulkan() { return std::unique_ptr<Renderer>(new VkR()); }
