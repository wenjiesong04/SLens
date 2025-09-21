<script setup lang="ts">

</script>

<template>
  <div class="login_container">
    <el-row :gutter="0">
      <el-col :span="14">
        <div class="grid-content ep-bg-purple" id="login_img" />
      </el-col>
      <el-col :span="10">
        <slot />
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.login_container {
  background: linear-gradient(180deg, rgba(243,232,255,0.8), rgba(224,242,254,0.8));
  height: 100vh;
  margin: 0;
  padding: 0;
  overflow: scroll;
}
.el-row {
  height: 100%;
}
.grid-content {
  height: 100%;
}
#login_img {
  border-right: 1px solid black;
  background-image: url("@/assets/images/login_img.jpg");
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  overflow: hidden;
}
</style>
